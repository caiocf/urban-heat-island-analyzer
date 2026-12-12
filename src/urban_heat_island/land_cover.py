"""LandCoverProvider: uso do solo e edificacoes do OpenStreetMap em partes (U2, BR6.1 a BR6.9).

Fluxo: partes do bbox com subdivisao (BR6.2), juncao sem duplicatas (BR6.3), nunca truncar em
silencio (BR6.4), classificacao (BR6.5), validacao, recorte e reprojecao (BR6.6), procedencia
(BR6.7), falha nomeada da fonte (BR6.8) e recusa de porta sintetica na execucao real (BR6.9).

A validacao real da fonte esta adiada (ADR-011): este modulo so e exercitado com respostas gravadas
e com o modo `--demo-synthetic`.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal

import shapely
from pyproj.exceptions import ProjError
from shapely.errors import GEOSException, ShapelyError
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, box, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.validation import make_valid

from urban_heat_island import crs
from urban_heat_island.aoi import AreaDefinition
from urban_heat_island.config import LandCoverSettings
from urban_heat_island.constants import DATA_ORIGIN_SYNTHETIC
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError, StageErrorCategory
from urban_heat_island.ports import FeatureBatch, VectorLayerName, VectorSourcePort
from urban_heat_island.resilience import call_with_policy

__all__ = [
    "LAYERS",
    "LandCoverLayer",
    "LandCoverProvider",
    "TileRecord",
    "classify",
]

STAGE: Final = "land-cover"
LAYERS: Final[tuple[VectorLayerName, ...]] = ("land_use", "building")
COUNT_PREFIX: Final = "land_cover_"
HASH_DECIMALS: Final = 6
LAYER_ID_LENGTH: Final = 12
CHILDREN_PER_TILE: Final = 4
Bbox = tuple[float, float, float, float]

# BR6.5: primeiro casamento em ordem. Cada regra: (chave da tag, valores, classe).
_CLASS_RULES: Final[tuple[tuple[str, frozenset[str], str], ...]] = (
    ("landuse", frozenset({"residential"}), "residential"),
    ("landuse", frozenset({"commercial", "retail"}), "commercial"),
    ("landuse", frozenset({"industrial"}), "industrial"),
    ("landuse", frozenset({"grass", "meadow", "forest"}), "vegetation"),
    ("leisure", frozenset({"park", "garden"}), "vegetation"),
    ("natural", frozenset({"wood", "scrub", "grassland"}), "vegetation"),
    ("natural", frozenset({"water"}), "water"),
    ("landuse", frozenset({"reservoir"}), "water"),
    ("landuse", frozenset({"farmland", "farmyard"}), "agriculture"),
)


@dataclass(frozen=True)
class TileRecord:
    """Registro de uma parte pedida a fonte (entities.md)."""

    tile_id: str
    layer: VectorLayerName
    feature_count: int
    status: Literal["complete", "subdivided"]


@dataclass(frozen=True)
class LandCoverLayer:
    """Uso do solo e edificacoes recortados e no CRS de destino. So e devolvida completa."""

    layer_id: str
    land_use_polygons: Mapping[str, Any]
    building_footprints: Mapping[str, Any]
    query: Mapping[str, str]
    extracted_at: datetime
    tile_log: tuple[TileRecord, ...]
    data_origin: str
    reference: str
    source_notes: tuple[str, ...] = ()
    completeness_status: Literal["complete"] = "complete"


@dataclass(frozen=True)
class _TileRequest:
    tile_id: str
    bbox: Bbox
    depth: int


def classify(properties: Mapping[str, Any]) -> str:
    """BR6.5: classe de uso do solo pelas tags; `unclassified` nunca e atribuida aqui."""
    tags: dict[str, Any] = {}
    nested = properties.get("tags")
    if isinstance(nested, Mapping):
        tags.update(nested)
    tags.update({k: v for k, v in properties.items() if k != "tags"})
    building = tags.get("building")
    if building is not None and str(building).lower() != "no":
        return "building"
    for key, values, label in _CLASS_RULES:
        if str(tags.get(key, "")).lower() in values:
            return label
    return "other"


def _polygonal(geometry: BaseGeometry) -> BaseGeometry | None:
    """Parte poligonal de uma geometria; `None` se nao houver nenhuma."""
    if isinstance(geometry, Polygon | MultiPolygon):
        return None if geometry.is_empty else geometry
    if isinstance(geometry, GeometryCollection):
        parts = [p for g in geometry.geoms if (p := _polygonal(g)) is not None]
        if not parts:
            return None
        return parts[0] if len(parts) == 1 else shapely.unary_union(parts)
    return None


def _geometry_hash(geometry: BaseGeometry) -> str:
    text = shapely.to_wkt(shapely.normalize(geometry), rounding_precision=HASH_DECIMALS, trim=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]


def _feature_key(properties: Mapping[str, Any], geometry: BaseGeometry) -> tuple[str, str]:
    osm_type, osm_id = properties.get("osm_type"), properties.get("osm_id")
    if osm_type is not None and osm_id is not None and str(osm_id) != "":
        return str(osm_type), str(osm_id).zfill(20)
    return "hash", _geometry_hash(geometry)


def split_tile(tile: _TileRequest) -> list[_TileRequest]:
    """BR6.2: divide a parte em 4, em ordem fixa (sudoeste, sudeste, noroeste, nordeste)."""
    west, south, east, north = tile.bbox
    mid_x, mid_y = (west + east) / 2.0, (south + north) / 2.0
    quadrants = (
        (west, south, mid_x, mid_y),
        (mid_x, south, east, mid_y),
        (west, mid_y, mid_x, north),
        (mid_x, mid_y, east, north),
    )
    return [
        _TileRequest(f"{tile.tile_id}.{index}", quadrant, tile.depth + 1)
        for index, quadrant in enumerate(quadrants)
    ]


def root_tiles(area: AreaDefinition, tile_size_deg: float) -> list[_TileRequest]:
    """BR6.2: partes de `tile_size_deg` sobre o bbox; partes que nao tocam a area sao omitidas."""
    west, south, east, north = area.bbox
    columns = max(1, math.ceil((east - west) / tile_size_deg - 1e-9))
    rows = max(1, math.ceil((north - south) / tile_size_deg - 1e-9))
    area_shape = area.shape()
    tiles: list[_TileRequest] = []
    for ix in range(columns):
        for iy in range(rows):
            tile_box = (
                west + ix * tile_size_deg,
                south + iy * tile_size_deg,
                min(west + (ix + 1) * tile_size_deg, east),
                min(south + (iy + 1) * tile_size_deg, north),
            )
            if box(*tile_box).intersects(area_shape):
                tiles.append(_TileRequest(f"t{ix}-{iy}", tile_box, 0))
    return tiles


class LandCoverProvider:
    """Contrato C1: `load(area, target_crs, context) -> LandCoverLayer`."""

    def __init__(
        self,
        source: VectorSourcePort,
        settings: LandCoverSettings | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._source = source
        self._settings = settings or LandCoverSettings()
        self._sleep = sleep

    # --- API publica --------------------------------------------------------------------

    def load(self, area: AreaDefinition, target_crs: str, context: RunContext) -> LandCoverLayer:
        self._check_origin(context)
        self._check_crs(target_crs)
        with context.step(STAGE):
            tile_log: list[TileRecord] = []
            raw: dict[VectorLayerName, list[Mapping[str, Any]]] = {}
            for layer in LAYERS:
                raw[layer] = self._fetch_layer(layer, area, context, tile_log)
            collections = {
                layer: self._prepare(layer, raw[layer], area, target_crs, context)
                for layer in LAYERS
            }
            extracted_at = context.now()
            query = self._query()
            result = LandCoverLayer(
                layer_id=self._layer_id(area, target_crs, query),
                land_use_polygons=collections["land_use"],
                building_footprints=collections["building"],
                query=query,
                extracted_at=extracted_at,
                tile_log=tuple(tile_log),
                data_origin=self._source.data_origin,
                reference=area.area_id,
                source_notes=tuple(self._source.source_notes),
            )
            self._record(context, result, tile_log)
            return result  # BR6.4: so chega aqui com todas as partes recuperadas

    # --- verificacoes de inicio ---------------------------------------------------------

    def _check_origin(self, context: RunContext) -> None:
        """BR6.9: a execucao real recusa uma porta sintetica."""
        demo = bool(context.config.get("demo_synthetic"))
        if self._source.data_origin == DATA_ORIGIN_SYNTHETIC and not demo:
            raise PipelineStageError(
                STAGE,
                "validation",
                "a fonte de uso do solo e sintetica, mas a execucao nao e o modo de demonstracao",
                detail={"source": self._source.source_name},
                remediation="Use uma fonte real ou rode com --demo-synthetic.",
            )

    @staticmethod
    def _check_crs(target_crs: str) -> None:
        try:
            crs.transform_point(0.0, 0.0, crs.WGS84, target_crs)
        except ProjError:
            raise PipelineStageError(
                STAGE,
                "validation",
                f"CRS de destino invalido: {target_crs}",
                remediation="Informe um CRS conhecido, por exemplo EPSG:32613.",
            ) from None

    # --- recuperacao em partes (BR6.2, BR6.4, BR6.8) --------------------------------------

    def _fetch_layer(
        self,
        layer: VectorLayerName,
        area: AreaDefinition,
        context: RunContext,
        tile_log: list[TileRecord],
    ) -> list[Mapping[str, Any]]:
        settings = self._settings
        stack = list(reversed(root_tiles(area, settings.tile_size_deg)))
        features: list[Mapping[str, Any]] = []
        requests = 0
        while stack:
            tile = stack.pop()
            if requests >= settings.max_requests_per_layer:
                raise self._fail(
                    "data_unavailable",
                    f"camada {layer}: teto de {settings.max_requests_per_layer} chamadas "
                    "(max_requests_per_layer) atingido antes de cobrir a area",
                    tile,
                    layer,
                    "limite de chamadas",
                    tile_log,
                    remediation=(
                        "Reduza a area, aumente max_requests_per_layer em [land_cover] ou use "
                        '[backend] vector = "overpass".'
                    ),
                )
            requests += 1
            batch = self._request(tile, layer, context, tile_log)
            if batch.limit_exceeded:
                if tile.depth >= settings.max_subdivision_depth:
                    raise self._fail(
                        "data_unavailable",
                        f"camada {layer}: a parte {tile.tile_id} excede o limite de "
                        f"{settings.max_features} feicoes na profundidade maxima "
                        f"{settings.max_subdivision_depth}",
                        tile,
                        layer,
                        "limite excedido na profundidade maxima",
                        tile_log,
                        remediation=(
                            "Reduza a area ou tile_size_deg, aumente max_subdivision_depth em "
                            '[land_cover] ou use [backend] vector = "overpass".'
                        ),
                    )
                tile_log.append(TileRecord(tile.tile_id, layer, 0, "subdivided"))
                context.add_count(f"{COUNT_PREFIX}tiles_subdivided")
                stack.extend(reversed(split_tile(tile)))
                continue
            tile_log.append(TileRecord(tile.tile_id, layer, len(batch.features), "complete"))
            features.extend(batch.features)
        context.add_count(f"{COUNT_PREFIX}requests_{layer}", requests)
        return features

    def _request(
        self,
        tile: _TileRequest,
        layer: VectorLayerName,
        context: RunContext,
        tile_log: list[TileRecord],
    ) -> FeatureBatch:
        name = f"{self._source.source_name}.{layer} {tile.tile_id}"
        try:
            batch = call_with_policy(
                lambda _timeout: self._source.fetch(tile.bbox, layer, self._settings.max_features),
                timeout_policy=context.timeout_policy,
                retry_policy=context.retry_policy,
                name=name,
                stage=STAGE,
                sleep=self._sleep,
            )
        except PipelineStageError as exc:
            raise self._fail(
                exc.category,
                f"fonte de uso do solo indisponivel ({self._source.source_name}): {exc.message}",
                tile,
                layer,
                exc.message,
                tile_log,
                remediation=(
                    "Tente de novo mais tarde ou configure [backend] vector = 'overpass'."
                    if self._source.source_name != "overpass"
                    else "Tente de novo mais tarde ou use [backend] vector = 'mcp' (geo-vector)."
                ),
                extra=exc.detail,
            ) from None
        context.add_count(f"{COUNT_PREFIX}tiles_requested")
        return batch

    def _fail(
        self,
        category: StageErrorCategory,
        message: str,
        tile: _TileRequest,
        layer: VectorLayerName,
        reason: str,
        tile_log: Sequence[TileRecord],
        *,
        remediation: str,
        extra: Mapping[str, str] | None = None,
    ) -> PipelineStageError:
        """BR6.4: a falha leva o `tile_log` e a parte que falhou em `failed_tile`."""
        detail: dict[str, object] = dict(extra or {})
        detail["failed_tile"] = json.dumps(
            {"tile_id": tile.tile_id, "layer": layer, "reason": reason}, ensure_ascii=False
        )
        detail["tile_log"] = json.dumps(
            [
                {
                    "tile_id": r.tile_id,
                    "layer": r.layer,
                    "count": r.feature_count,
                    "status": r.status,
                }
                for r in tile_log
            ],
            ensure_ascii=False,
        )
        return PipelineStageError(STAGE, category, message, detail=detail, remediation=remediation)

    # --- juncao, classificacao, recorte e reprojecao (BR6.3, BR6.5, BR6.6) ---------------

    def _prepare(
        self,
        layer: VectorLayerName,
        raw: Sequence[Mapping[str, Any]],
        area: AreaDefinition,
        target_crs: str,
        context: RunContext,
    ) -> dict[str, Any]:
        groups: dict[tuple[str, str], list[tuple[Mapping[str, Any], BaseGeometry]]] = defaultdict(
            list
        )
        for feature in raw:
            geometry = self._parse_geometry(feature)
            if geometry is None:
                context.add_count(f"{COUNT_PREFIX}invalid")
                continue
            props = feature.get("properties") or {}
            groups[_feature_key(props, geometry)].append((props, geometry))
        area_shape = area.shape()
        out: list[dict[str, Any]] = []
        for key in sorted(groups):
            built = self._build_feature(layer, key, groups[key], area_shape, target_crs, context)
            if built is not None:
                out.append(built)
        context.set_count(f"{COUNT_PREFIX}{layer}_features", len(out))
        return {"type": "FeatureCollection", "features": out}

    @staticmethod
    def _parse_geometry(feature: Mapping[str, Any]) -> BaseGeometry | None:
        raw = feature.get("geometry")
        if not raw:
            return None
        try:
            geometry = shape(raw)
        except (ValueError, TypeError, KeyError, AttributeError, ShapelyError):
            return None
        return None if geometry.is_empty else geometry

    def _build_feature(
        self,
        layer: VectorLayerName,
        key: tuple[str, str],
        pieces: list[tuple[Mapping[str, Any], BaseGeometry]],
        area_shape: BaseGeometry,
        target_crs: str,
        context: RunContext,
    ) -> dict[str, Any] | None:
        polygonal = [p for _, g in pieces if (p := _polygonal(g)) is not None]
        if not polygonal:
            context.add_count(f"{COUNT_PREFIX}non_polygon_dropped")
            return None
        unique: dict[str, BaseGeometry] = {}
        for part in polygonal:  # copias inteiras identicas (feicao em varias partes) valem uma
            unique.setdefault(_geometry_hash(part), part)
        polygonal = list(unique.values())
        try:
            merged = polygonal[0] if len(polygonal) == 1 else shapely.unary_union(polygonal)
            if not merged.is_valid:
                merged = make_valid(merged)
            merged = _polygonal(merged)
            if merged is None:
                context.add_count(f"{COUNT_PREFIX}invalid")
                return None
            clipped = _polygonal(merged.intersection(area_shape))
        except GEOSException:
            context.add_count(f"{COUNT_PREFIX}invalid")
            return None
        if clipped is None:
            context.add_count(f"{COUNT_PREFIX}clipped_out")
            return None
        projected = crs.transform_geometry(clipped, crs.WGS84, target_crs)
        properties: dict[str, Any] = {}
        for props, _ in reversed(pieces):
            properties.update(props)
        osm_type = None if key[0] == "hash" else key[0]
        osm_id = None if key[0] == "hash" else key[1].lstrip("0") or "0"
        label = "building" if layer == "building" else classify(properties)
        return {
            "type": "Feature",
            "geometry": dict(mapping(projected)),
            "properties": {
                "land_cover_class": label,
                "osm_type": osm_type,
                "osm_id": osm_id,
                "layer": layer,
            },
        }

    # --- consulta, identificador e procedencia (BR6.7) -------------------------------------

    def _query(self) -> dict[str, str]:
        settings = self._settings
        return {
            "source": self._source.source_name,
            "layers": ",".join(LAYERS),
            "tile_size_deg": str(settings.tile_size_deg),
            "max_features": str(settings.max_features),
            "max_subdivision_depth": str(settings.max_subdivision_depth),
        }

    @staticmethod
    def _layer_id(area: AreaDefinition, target_crs: str, query: Mapping[str, str]) -> str:
        text = json.dumps([area.area_id, target_crs, dict(query)], sort_keys=True)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:LAYER_ID_LENGTH]

    def _record(
        self, context: RunContext, result: LandCoverLayer, tile_log: Sequence[TileRecord]
    ) -> None:
        counts = context.record.counts
        for name in ("non_polygon_dropped", "clipped_out", "invalid"):
            counts.setdefault(f"{COUNT_PREFIX}{name}", 0)
        counts.setdefault(f"{COUNT_PREFIX}tiles_subdivided", 0)
        per_tile = {f"{r.layer}:{r.tile_id}": r.feature_count for r in tile_log}
        details: dict[str, object] = {
            **result.query,
            "extracted_at_utc": result.extracted_at.isoformat(),
            "data_origin": result.data_origin,
            "land_use_features": counts.get(f"{COUNT_PREFIX}land_use_features", 0),
            "building_features": counts.get(f"{COUNT_PREFIX}building_features", 0),
            "tiles_requested": counts.get(f"{COUNT_PREFIX}tiles_requested", 0),
            "tiles_subdivided": counts.get(f"{COUNT_PREFIX}tiles_subdivided", 0),
            "non_polygon_dropped": counts[f"{COUNT_PREFIX}non_polygon_dropped"],
            "clipped_out": counts[f"{COUNT_PREFIX}clipped_out"],
            "invalid": counts[f"{COUNT_PREFIX}invalid"],
            "tile_feature_counts": json.dumps(per_tile, sort_keys=True),
        }
        context.record_provenance(
            step=STAGE,
            source_kind="openstreetmap",
            source_name=self._source.source_name,
            reference=self._source.reference,
            details=details,
        )
        context.logger.info(
            "uso do solo: %s feicoes de uso do solo, %s edificacoes, origem %s",
            details["land_use_features"],
            details["building_features"],
            result.data_origin,
        )
