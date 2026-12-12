"""HeatIslandDetector: ilhas de calor em celulas H3 (U3, BR7.1 a BR7.10).

Fluxo: agrega os pixels validos da LST em celulas H3 de resolucao 9 (BR7.1), classifica a cobertura
de cada celula sem dupla contagem (BR7.4), aplica o limiar media mais 2 desvios (BR7.2, BR7.3),
agrupa as celulas quentes por adjacencia H3 (BR7.5), calcula atributos e ranking (BR7.6, BR7.7).

Calculo local e deterministico, sem rede (ADR-009, BR7.8). Nada aqui grava arquivos (U5). Um
resultado calculado a partir de qualquer entrada sintetica e sintetico (BR7.10, ADR-011).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final, Literal

import h3
import numpy as np
import rasterio
import shapely
from shapely.errors import GEOSException, ShapelyError
from shapely.geometry import Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.strtree import STRtree
from shapely.validation import make_valid

from urban_heat_island import crs
from urban_heat_island.config import H3_RESOLUTION, DetectionSettings
from urban_heat_island.constants import DATA_ORIGIN_REAL, DATA_ORIGIN_SYNTHETIC, SYNTHETIC_LABEL
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.land_cover import LandCoverLayer
from urban_heat_island.lst import LstRaster

__all__ = [
    "CoverIndex",
    "DetectionResult",
    "HeatCell",
    "HeatIsland",
    "HeatIslandDetector",
    "cell_polygon",
]

STAGE: Final = "heat-islands"
UNCLASSIFIED: Final = "unclassified"
BUILDING: Final = "building"
OTHER: Final = "other"
THRESHOLD_STD_FACTOR: Final = 2.0
AREA_TIE_M2: Final = 1e-9
AREA_DECIMALS: Final = 6
REST_TOLERANCE: Final = 1e-9
COUNT_PREFIX: Final = "heat_islands_"

DetectionStatus = Literal["islands_detected", "no_islands_detected", "threshold_unreliable"]
StatusReason = Literal["insufficient_valid_h3_cells", "zero_standard_deviation"]


@dataclass(frozen=True)
class HeatCell:
    """Celula H3 com pelo menos um pixel valido (entities.md)."""

    h3_index: str
    lst_mean: float
    valid_pixel_count: int
    dominant_cover: str
    is_hot: bool
    cover_shares: Mapping[str, float]
    reference: str


@dataclass(frozen=True)
class HeatIsland:
    """Grupo conexo de celulas quentes, com atributos e posicao no ranking."""

    island_id: str
    rank: int
    cell_count: int
    area_km2: float
    lst_mean: float
    lst_max: float
    dominant_cover: str
    cover_shares: Mapping[str, float]
    centroid: tuple[float, float]
    cell_indexes: Sequence[str]


@dataclass(frozen=True)
class DetectionResult:
    cells: Sequence[HeatCell]
    islands: Sequence[HeatIsland]
    status: DetectionStatus
    status_reason: StatusReason | None
    valid_cell_count: int
    excluded_cell_count: int
    mean_lst: float | None
    std_lst: float | None
    data_origin: str

    @property
    def label(self) -> str | None:
        """Rotulo obrigatorio de um resultado sintetico (ADR-011); `None` para dados reais."""
        return SYNTHETIC_LABEL if self.data_origin == DATA_ORIGIN_SYNTHETIC else None


@dataclass(frozen=True)
class _CellCover:
    """Areas por classe de uma celula, em m2 no CRS projetado, e a area de referencia."""

    areas: Mapping[str, float]
    total: float


# --- H3 e geometria ----------------------------------------------------------------------------


def cell_polygon(cell: str) -> Polygon:
    """Poligono da celula H3 em WGS84, com eixos (longitude, latitude)."""
    return Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(cell)])


def _polygonal_parts(geometry: BaseGeometry) -> list[BaseGeometry]:
    """Partes poligonais nao vazias de uma geometria (corrigida com `make_valid`, se preciso)."""
    if geometry.is_empty:
        return []
    if not geometry.is_valid:
        geometry = make_valid(geometry)
    parts: list[BaseGeometry] = []
    for part in shapely.get_parts(geometry):
        if part.geom_type == "Polygon":
            if not part.is_empty:
                parts.append(part)
        elif part.geom_type in ("MultiPolygon", "GeometryCollection"):
            parts.extend(_polygonal_parts(part))
    return parts


def _features(collection: Mapping[str, Any]) -> Iterable[tuple[Mapping[str, Any], BaseGeometry]]:
    for feature in collection.get("features") or ():
        raw = feature.get("geometry")
        if not raw:
            continue
        try:
            geometry = shape(raw)
        except (ValueError, TypeError, KeyError, AttributeError, ShapelyError):
            continue
        yield feature.get("properties") or {}, geometry


def dominant_class(areas: Mapping[str, float]) -> str:
    """Classe de maior area; empate (diferenca menor que 1e-9 m2) vai para o menor rotulo."""
    best = max(areas.values())
    return min(label for label, area in areas.items() if area >= best - AREA_TIE_M2)


def shares_from_areas(areas: Mapping[str, float], total: float) -> dict[str, float]:
    """Participacao em area por classe; classes com area zero ficam fora."""
    return {label: area / total for label, area in sorted(areas.items()) if area > 0}


class CoverIndex:
    """Regioes disjuntas por classe (BR7.4) sob um `STRtree`.

    Precedencia: `building` (uniao de `building_footprints` com os poligonos de classe building),
    depois as demais classes em ordem alfabetica, cada uma menos o que as anteriores ja tomaram.
    """

    def __init__(self, land_cover: LandCoverLayer) -> None:
        by_class: dict[str, list[BaseGeometry]] = {}
        for _, geometry in _features(land_cover.building_footprints):
            by_class.setdefault(BUILDING, []).extend(_polygonal_parts(geometry))
        for props, geometry in _features(land_cover.land_use_polygons):
            label = str(props.get("land_cover_class") or OTHER)
            by_class.setdefault(label, []).extend(_polygonal_parts(geometry))
        order = ([BUILDING] if BUILDING in by_class else []) + sorted(
            label for label in by_class if label != BUILDING
        )
        self._geometries: list[BaseGeometry] = []
        self._labels: list[str] = []
        taken: BaseGeometry | None = None
        try:
            for label in order:
                if not by_class[label]:
                    continue
                region = shapely.union_all(by_class[label])
                if taken is not None:
                    region = region.difference(taken)
                for part in _polygonal_parts(region):
                    self._geometries.append(part)
                    self._labels.append(label)
                taken = region if taken is None else shapely.union_all([taken, region])
        except GEOSException as exc:
            raise PipelineStageError(
                STAGE, "internal", f"falha ao montar as regioes de cobertura: {exc}"
            ) from None
        self._tree = STRtree(self._geometries)

    @property
    def polygon_count(self) -> int:
        return len(self._geometries)

    def intersections(self, polygon: BaseGeometry) -> list[tuple[str, float]]:
        """Pares (classe, area) dos poligonos que cruzam a celula, em ordem estavel."""
        if not self._geometries:
            return []
        out: list[tuple[str, float]] = []
        try:
            for index in sorted(int(i) for i in self._tree.query(polygon, predicate="intersects")):
                area = float(self._geometries[index].intersection(polygon).area)
                if area > 0:
                    out.append((self._labels[index], area))
        except GEOSException as exc:
            raise PipelineStageError(
                STAGE, "internal", f"falha ao cruzar a celula com a cobertura: {exc}"
            ) from None
        return out

    def classify(self, projected_cell: BaseGeometry) -> tuple[_CellCover, int]:
        """Areas por classe da celula (soma igual a area de referencia) e pares cruzados."""
        pairs = self.intersections(projected_cell)
        areas: dict[str, float] = {}
        for label, area in pairs:
            areas[label] = areas.get(label, 0.0) + area
        reference = float(projected_cell.area)
        covered = sum(areas.values())
        rest = max(0.0, reference - covered)
        if rest > reference * REST_TOLERANCE:  # descarta resto de arredondamento
            areas[UNCLASSIFIED] = rest
        return _CellCover(areas, covered + rest), len(pairs)


# --- agregacao ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Aggregate:
    cells: tuple[str, ...]  # ordenadas
    mean: Mapping[str, float]
    count: Mapping[str, int]
    excluded: int


def _aggregate(lst: LstRaster) -> _Aggregate:
    """BR7.1: media por celula H3 dos pixels validos, lida da grade local gravada por U1."""
    try:
        with rasterio.open(lst.pixel_grid_ref) as dataset:
            data = dataset.read(1).astype(np.float64)
            transform = dataset.transform
    except (OSError, rasterio.errors.RasterioError) as exc:
        raise PipelineStageError(
            STAGE,
            "source_unavailable",
            f"nao foi possivel ler a grade de LST {lst.pixel_grid_ref}: {exc}",
            remediation="Confira se o raster local de LST existe e esta legivel.",
        ) from None
    rows, cols = np.indices(data.shape)
    col_c, row_c = cols.ravel() + 0.5, rows.ravel() + 0.5
    xs = transform.a * col_c + transform.b * row_c + transform.c
    ys = transform.d * col_c + transform.e * row_c + transform.f
    lon, lat = crs.transform_points(xs, ys, lst.crs, crs.WGS84)
    cell_ids = np.array(
        [
            h3.latlng_to_cell(la, lo, H3_RESOLUTION)
            for la, lo in zip(lat.tolist(), lon.tolist(), strict=True)
        ]
    )
    values = data.ravel()
    valid = np.isfinite(values) & (values != lst.nodata_value)
    unique, inverse = np.unique(cell_ids, return_inverse=True)
    counts = np.bincount(inverse, weights=valid.astype(np.float64), minlength=len(unique))
    sums = np.bincount(inverse, weights=np.where(valid, values, 0.0), minlength=len(unique))
    keep = counts > 0
    cells = tuple(str(c) for c in unique[keep])
    mean = {
        str(c): float(s / n) for c, s, n in zip(unique[keep], sums[keep], counts[keep], strict=True)
    }
    count = {str(c): int(n) for c, n in zip(unique[keep], counts[keep], strict=True)}
    return _Aggregate(cells, mean, count, int((~keep).sum()))


# --- ilhas -------------------------------------------------------------------------------------


def _components(hot: Iterable[str]) -> list[list[str]]:
    """BR7.5: componentes conexos das celulas quentes a distancia H3 1."""
    pending = set(hot)
    groups: list[list[str]] = []
    while pending:
        seed = min(pending)
        pending.discard(seed)
        group, queue = [seed], deque([seed])
        while queue:
            current = queue.popleft()
            for neighbour in sorted(set(h3.grid_disk(current, 1)) & pending):
                pending.discard(neighbour)
                group.append(neighbour)
                queue.append(neighbour)
        groups.append(sorted(group))
    return sorted(groups, key=lambda g: g[0])


def rank_islands(islands: Sequence[HeatIsland]) -> list[HeatIsland]:
    """BR7.7: area decrescente, depois LST media decrescente, depois `island_id`; rank de 1."""
    ordered = sorted(islands, key=lambda i: (-i.area_km2, -i.lst_mean, i.island_id))
    return [replace(island, rank=position) for position, island in enumerate(ordered, start=1)]


class HeatIslandDetector:
    """Contrato C2: `detect(lst, land_cover, context) -> DetectionResult`."""

    def __init__(self, settings: DetectionSettings | None = None) -> None:
        self._settings = settings or DetectionSettings()

    def detect(
        self, lst: LstRaster, land_cover: LandCoverLayer, context: RunContext
    ) -> DetectionResult:
        if not lst.statistics_available:
            raise PipelineStageError(
                STAGE,
                "internal",
                "detect foi chamado sem pixel valido na LST (statistics_available falso)",
                remediation="O PipelineCli nao deve chamar a deteccao sem pixel valido.",
            )
        with context.step(STAGE):
            origin = (
                DATA_ORIGIN_REAL
                if lst.data_origin == DATA_ORIGIN_REAL
                and land_cover.data_origin == DATA_ORIGIN_REAL
                else DATA_ORIGIN_SYNTHETIC
            )
            aggregate = _aggregate(lst)
            covers, pairs = self._classify(aggregate.cells, CoverIndex(land_cover), lst.crs)
            reference = f"{lst.lst_id}+{land_cover.layer_id}"
            result = self._build(aggregate, covers, reference, origin)
            self._record(context, lst, land_cover, result, pairs)
            return result

    # --- cobertura por celula (BR7.4) ----------------------------------------------------

    @staticmethod
    def _classify(
        cells: Sequence[str], index: CoverIndex, target_crs: str
    ) -> tuple[dict[str, _CellCover], int]:
        covers: dict[str, _CellCover] = {}
        pairs = 0
        for cell in cells:
            projected = crs.transform_geometry(cell_polygon(cell), crs.WGS84, target_crs)
            covers[cell], found = index.classify(projected)
            pairs += found
        return covers, pairs

    # --- limiar, ilhas e ranking (BR7.2, BR7.3, BR7.5 a BR7.9) ----------------------------

    def _build(
        self,
        aggregate: _Aggregate,
        covers: Mapping[str, _CellCover],
        reference: str,
        origin: str,
    ) -> DetectionResult:
        cells = aggregate.cells
        values = np.array([aggregate.mean[c] for c in cells], dtype=np.float64)
        mean = float(values.mean()) if len(values) else None
        std = float(values.std()) if len(values) else None
        reason: StatusReason | None = None
        if len(cells) < self._settings.min_valid_cells:
            reason = "insufficient_valid_h3_cells"
        elif std == 0.0 or float(np.ptp(values)) == 0.0:
            std, reason = 0.0, "zero_standard_deviation"
        hot: set[str] = set()
        if reason is None:
            assert mean is not None and std is not None
            limit = mean + THRESHOLD_STD_FACTOR * std
            hot = {c for c in cells if aggregate.mean[c] > limit}
        heat_cells = tuple(
            HeatCell(
                h3_index=c,
                lst_mean=aggregate.mean[c],
                valid_pixel_count=aggregate.count[c],
                dominant_cover=dominant_class(covers[c].areas),
                is_hot=c in hot,
                cover_shares=shares_from_areas(covers[c].areas, covers[c].total),
                reference=reference,
            )
            for c in cells
        )
        islands = rank_islands(
            [self._island(group, aggregate, covers) for group in _components(hot)]
        )
        status: DetectionStatus = (
            "threshold_unreliable"
            if reason is not None
            else "islands_detected" if islands else "no_islands_detected"
        )
        return DetectionResult(
            cells=heat_cells,
            islands=tuple(islands),
            status=status,
            status_reason=reason,
            valid_cell_count=len(cells),
            excluded_cell_count=aggregate.excluded,
            mean_lst=mean,
            std_lst=std,
            data_origin=origin,
        )

    @staticmethod
    def _island(
        group: Sequence[str], aggregate: _Aggregate, covers: Mapping[str, _CellCover]
    ) -> HeatIsland:
        """BR7.6: atributos de um grupo de celulas quentes (o rank e dado depois)."""
        pixels = sum(aggregate.count[c] for c in group)
        weighted = sum(aggregate.mean[c] * aggregate.count[c] for c in group) / pixels
        areas: dict[str, float] = {}
        for cell in group:
            for label, area in covers[cell].areas.items():
                areas[label] = areas.get(label, 0.0) + area
        total = sum(covers[c].total for c in group)
        centroid = shapely.union_all([cell_polygon(c) for c in group]).centroid
        return HeatIsland(
            island_id=f"HI-{group[0]}",
            rank=0,
            cell_count=len(group),
            area_km2=round(sum(h3.cell_area(c, unit="km^2") for c in group), AREA_DECIMALS),
            lst_mean=weighted,
            lst_max=max(aggregate.mean[c] for c in group),
            dominant_cover=dominant_class(areas),
            cover_shares=shares_from_areas(areas, total),
            centroid=(float(centroid.x), float(centroid.y)),
            cell_indexes=tuple(group),
        )

    # --- procedencia (BR7.10) --------------------------------------------------------------

    def _record(
        self,
        context: RunContext,
        lst: LstRaster,
        land_cover: LandCoverLayer,
        result: DetectionResult,
        pairs: int,
    ) -> None:
        divergent = lst.data_origin != land_cover.data_origin
        context.set_count(f"{COUNT_PREFIX}valid_cells", result.valid_cell_count)
        context.set_count(f"{COUNT_PREFIX}excluded_cells", result.excluded_cell_count)
        context.set_count(f"{COUNT_PREFIX}islands", len(result.islands))
        context.set_count(f"{COUNT_PREFIX}cover_pairs", pairs)
        if divergent:
            context.logger.warning(
                "origens de dados divergentes (LST %s, uso do solo %s): resultado %s",
                lst.data_origin,
                land_cover.data_origin,
                result.data_origin,
            )
        context.record_provenance(
            step=STAGE,
            source_kind="local_computation",
            source_name="HeatIslandDetector",
            reference=f"{lst.lst_id}+{land_cover.layer_id}",
            details={
                "h3_resolution": H3_RESOLUTION,
                "threshold": f"mean + {THRESHOLD_STD_FACTOR:g} std",
                "min_valid_cells": self._settings.min_valid_cells,
                "mean_lst": "" if result.mean_lst is None else repr(result.mean_lst),
                "std_lst": "" if result.std_lst is None else repr(result.std_lst),
                "valid_cell_count": result.valid_cell_count,
                "excluded_cell_count": result.excluded_cell_count,
                "island_count": len(result.islands),
                "status": result.status,
                "status_reason": result.status_reason or "",
                "lst_data_origin": lst.data_origin,
                "land_cover_data_origin": land_cover.data_origin,
                "data_origin": result.data_origin,
                "divergent_origins": str(divergent).lower(),
            },
        )
        context.logger.info(
            "ilhas de calor: %d celulas validas, %d ilhas, estado %s, origem %s",
            result.valid_cell_count,
            len(result.islands),
            result.status,
            result.data_origin,
        )
