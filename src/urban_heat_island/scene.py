"""LandsatSceneSelector: escolha determinista da cena Landsat 8 ou 9 de nivel 1 (BR2.1 a BR2.8)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from shapely.geometry import shape

from urban_heat_island.aoi import AreaDefinition, DateWindow
from urban_heat_island.constants import (
    ASSET_KEYS,
    CLOUD_COVER_LIMIT,
    CLOUD_COVER_PROPERTY,
    COLLECTION,
    DATA_ORIGIN_REAL,
    FALLBACK_WINDOW_DAYS,
    INITIAL_WINDOW_DAYS,
    PLATFORM_PROPERTY,
    PLATFORMS,
    PROVIDER,
    STAC_SEARCH_LIMIT,
)
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.redaction import SensitiveUrl

STAGE = "scene-selection"


@dataclass(frozen=True)
class SceneSelection:
    """Cena escolhida, com as janelas de busca e os enderecos dos ativos (entities.md)."""

    scene_id: str
    platform: str
    collection: str
    provider: str
    acquired_at: datetime | None
    cloud_cover: float | None
    reference_date: date
    initial_window: DateWindow
    fallback_window: DateWindow
    selected_window: Literal["initial", "fallback"]
    asset_hrefs: Mapping[str, SensitiveUrl]
    calibration_ref: SensitiveUrl
    # Grade do raster, lida das propriedades proj:* do item (janela de pixels sem abrir o arquivo).
    proj_epsg: int | None = None
    proj_shape: tuple[int, int] | None = None
    proj_transform: tuple[float, ...] | None = None
    data_origin: str = DATA_ORIGIN_REAL


def search_windows(reference: date) -> tuple[DateWindow, DateWindow]:
    """BR2.2: 16 e 30 dias terminando na data de referencia, extremos incluidos."""
    return (
        DateWindow(reference - timedelta(days=INITIAL_WINDOW_DAYS - 1), reference),
        DateWindow(reference - timedelta(days=FALLBACK_WINDOW_DAYS - 1), reference),
    )


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _acquired_at(item: Mapping[str, Any]) -> datetime | None:
    props = item.get("properties") or {}
    return _parse_datetime(props.get("datetime") or item.get("datetime"))


def _cloud_cover(item: Mapping[str, Any]) -> float | None:
    value = (item.get("properties") or {}).get(CLOUD_COVER_PROPERTY)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _ineligible_reason(item: Mapping[str, Any], area: AreaDefinition) -> str | None:
    """BR2.3: motivo de descarte, ou None quando a cena e elegivel."""
    props = item.get("properties") or {}
    if item.get("collection", COLLECTION) != COLLECTION:
        return "collection"
    if props.get(PLATFORM_PROPERTY) not in PLATFORMS:
        return "platform"
    cloud = _cloud_cover(item)
    if cloud is None:
        return "cloud_cover_missing"
    if not cloud < CLOUD_COVER_LIMIT:
        return "cloud_cover"
    if _acquired_at(item) is None:
        return "datetime_missing"
    geometry = item.get("geometry")
    if not isinstance(geometry, Mapping):
        return "geometry_missing"
    try:
        covers = shape(geometry).covers(area.shape())
    except (ValueError, TypeError, AttributeError):
        return "geometry_invalid"
    return None if covers else "area_not_covered"


def _order_key(item: Mapping[str, Any]) -> tuple[float, float, str]:
    acquired = _acquired_at(item)
    assert acquired is not None  # so itens elegiveis chegam aqui
    return (-acquired.timestamp(), _cloud_cover(item) or 0.0, str(item.get("id")))


class LandsatSceneSelector:
    def __init__(self, ctx: RunContext, server: str, *, collection: str = COLLECTION) -> None:
        self._ctx = ctx
        self._server = server
        self._collection = collection

    def select(self, area: AreaDefinition, reference_date: date) -> SceneSelection:
        if self._collection != COLLECTION:
            raise PipelineStageError(
                STAGE,
                "validation",
                f"a colecao {self._collection} ja e um produto processado: a calibracao de DN "
                "nao e aplicada a produto ja processado e essa configuracao nao e suportada "
                "nesta versao",
                remediation=f"Use a colecao {COLLECTION} (nivel 1, em DN).",
            )
        initial, fallback = search_windows(reference_date)
        chosen = self._pick(area, initial)
        selected: Literal["initial", "fallback"] = "initial"
        if chosen is None:
            chosen = self._pick(area, fallback)
            selected = "fallback"
        if chosen is None:
            raise PipelineStageError(
                STAGE,
                "data_unavailable",
                f"nenhuma cena Landsat 8 ou 9 elegivel para a area {area.bbox} nas janelas "
                f"{initial.start} a {initial.end} e {fallback.start} a {fallback.end} "
                f"(cobertura de nuvens abaixo de {CLOUD_COVER_LIMIT:.0f} por cento)",
                detail={
                    "area_bbox": str(area.bbox),
                    "initial_window": f"{initial.start}/{initial.end}",
                    "fallback_window": f"{fallback.start}/{fallback.end}",
                    "cloud_limit": f"{CLOUD_COVER_LIMIT:.0f}",
                },
                remediation="Informe outra --reference-date ou uma area coberta por outra cena.",
            )
        selection = self._build(chosen, reference_date, initial, fallback, selected)
        self._ctx.record_provenance(
            step=STAGE,
            source_kind="stac_catalog",
            source_name=self._server,
            reference=selection.calibration_ref,
            details={
                "scene_id": selection.scene_id,
                "selected_window": selected,
                "collection": selection.collection,
            },
        )
        return selection

    def _pick(self, area: AreaDefinition, window: DateWindow) -> Mapping[str, Any] | None:
        result = self._ctx.call_tool(
            self._server,
            "stac_search_multi",
            {
                "bbox": list(area.bbox),
                "datetime_range": [
                    f"{window.start.isoformat()}T00:00:00Z",
                    f"{window.end.isoformat()}T23:59:59Z",
                ],
                "collections": [self._collection],
                "limit": STAC_SEARCH_LIMIT,
            },
            stage=STAGE,
        )
        unique: dict[str, Mapping[str, Any]] = {}
        for item in result.get("items", []):
            if isinstance(item, Mapping) and item.get("id") is not None:
                unique.setdefault(str(item["id"]), item)
        reasons: Counter[str] = Counter()
        eligible: list[Mapping[str, Any]] = []
        for item in unique.values():
            reason = _ineligible_reason(item, area)
            if reason is None:
                eligible.append(item)
            else:
                reasons[reason] += 1
        self._ctx.add_count("candidate_scenes", len(unique))
        self._ctx.add_count("eligible_scenes", len(eligible))
        self._ctx.logger.info(
            "janela %s a %s: %d candidatas, %d elegiveis, descartes por motivo %s",
            window.start,
            window.end,
            len(unique),
            len(eligible),
            dict(sorted(reasons.items())),
        )
        return min(eligible, key=_order_key) if eligible else None

    def _build(
        self,
        item: Mapping[str, Any],
        reference: date,
        initial: DateWindow,
        fallback: DateWindow,
        selected: Literal["initial", "fallback"],
    ) -> SceneSelection:
        """BR2.7: valida so os metadados do catalogo (ativos e nuvens), sem baixar nada."""
        assets = item.get("assets") or {}
        hrefs: dict[str, SensitiveUrl] = {}
        for logical, real in ASSET_KEYS.items():
            asset = assets.get(real)
            href = asset.get("href") if isinstance(asset, Mapping) else None
            if not isinstance(href, str) or not href:
                raise PipelineStageError(
                    STAGE,
                    "data_unavailable",
                    f"a cena {item.get('id')} nao traz o ativo {real} ({logical})",
                    detail={"scene_id": str(item.get("id")), "asset": real},
                    remediation="Escolha outra data de referencia ou confira ASSET_KEYS.",
                )
            hrefs[logical] = SensitiveUrl(href)
        props = item.get("properties") or {}
        epsg = props.get("proj:epsg")
        grid = props.get("proj:shape")
        transform = props.get("proj:transform")
        return SceneSelection(
            scene_id=str(item["id"]),
            platform=str(props[PLATFORM_PROPERTY]),
            collection=str(item.get("collection", self._collection)),
            provider=PROVIDER,
            acquired_at=_acquired_at(item),
            cloud_cover=_cloud_cover(item),
            reference_date=reference,
            initial_window=initial,
            fallback_window=fallback,
            selected_window=selected,
            asset_hrefs=hrefs,
            calibration_ref=hrefs["mtl"],
            proj_epsg=int(epsg) if isinstance(epsg, int | float) else None,
            proj_shape=(
                (int(grid[0]), int(grid[1]))
                if isinstance(grid, list | tuple) and len(grid) == 2
                else None
            ),
            proj_transform=(
                tuple(float(v) for v in transform[:6])
                if isinstance(transform, list | tuple) and len(transform) >= 6
                else None
            ),
        )
