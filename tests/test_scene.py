"""Testes do LandsatSceneSelector com catalogo simulado so em teste (BR2.1 a BR2.8)."""

from __future__ import annotations

from datetime import date

import pytest

from helpers import make_item
from urban_heat_island.aoi import area_from_bbox
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.redaction import clear_registered_secrets
from urban_heat_island.scene import LandsatSceneSelector, search_windows

AREA = area_from_bbox((-105.00, 39.74, -104.96, 39.78))
REFERENCE = date(2026, 12, 11)
COVERING = {
    "type": "Polygon",
    "coordinates": [
        [[-107.1, 39.2], [-104.4, 39.2], [-104.4, 41.4], [-107.1, 41.4], [-107.1, 39.2]]
    ],
}
PARTIAL = {
    "type": "Polygon",
    "coordinates": [
        [[-104.98, 39.2], [-104.4, 39.2], [-104.4, 41.4], [-104.98, 41.4], [-104.98, 39.2]]
    ],
}


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


def _item(scene_id, **kwargs):
    kwargs.setdefault("geometry", COVERING)
    return make_item(scene_id, **kwargs)


class FakeCatalog:
    """Devolve itens por janela: a primeira chamada e a janela inicial, a segunda o fallback."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def call(self, server, tool, arguments):
        self.calls.append((server, tool, dict(arguments)))
        items = self.responses[min(len(self.calls), len(self.responses)) - 1]
        return {"items": items, "sources": [], "partial": False}


def _select(*responses, collection="landsat-c2l1"):
    catalog = FakeCatalog(*responses)
    ctx = RunContext(config={}, tools=catalog)
    selector = LandsatSceneSelector(ctx, "geo-stac", collection=collection)
    return selector.select(AREA, REFERENCE), catalog, ctx


def test_windows_are_16_and_30_days_with_inclusive_ends():
    initial, fallback = search_windows(REFERENCE)
    assert (initial.start, initial.end) == (date(2026, 11, 26), REFERENCE)
    assert (initial.end - initial.start).days + 1 == 16
    assert (fallback.start, fallback.end) == (date(2026, 11, 12), REFERENCE)
    assert (fallback.end - fallback.start).days + 1 == 30


def test_selects_most_recent_then_lowest_cloud_then_scene_id():
    older = _item("LC08_A", platform="LANDSAT_8", cloud=1.0, when="2026-12-01T17:00:00Z")
    newer_cloudy = _item("LC09_B", cloud=15.0, when="2026-12-05T17:00:00Z")
    newer_clear = _item("LC09_C", cloud=3.0, when="2026-12-05T17:00:00Z")
    tie_b = _item("LC09_Z", cloud=3.0, when="2026-12-09T17:00:00Z")
    tie_a = _item("LC09_Y", cloud=3.0, when="2026-12-09T17:00:00Z")
    selection, catalog, _ = _select([older, newer_cloudy, newer_clear, tie_b, tie_a])
    assert selection.scene_id == "LC09_Y"
    assert selection.selected_window == "initial"
    assert len(catalog.calls) == 1
    server, tool, arguments = catalog.calls[0]
    assert (server, tool) == ("geo-stac", "stac_search_multi")
    assert arguments["datetime_range"] == ["2026-11-26T00:00:00Z", "2026-12-11T23:59:59Z"]
    assert arguments["collections"] == ["landsat-c2l1"]
    assert arguments["bbox"] == list(AREA.bbox)


def test_selection_carries_windows_assets_and_grid():
    selection, _, ctx = _select([_item("LC09_OK", cloud=7.5)])
    assert selection.reference_date == REFERENCE
    assert selection.initial_window.start == date(2026, 11, 26)
    assert selection.fallback_window.start == date(2026, 11, 12)
    assert set(selection.asset_hrefs) == {"lwir11", "red", "nir08", "qa_pixel", "mtl"}
    assert selection.calibration_ref == selection.asset_hrefs["mtl"]
    assert selection.cloud_cover == 7.5
    assert selection.platform == "LANDSAT_9"
    assert selection.acquired_at is not None and selection.acquired_at.tzinfo is not None
    assert selection.proj_epsg == 32613
    assert selection.proj_shape == (7901, 7791)
    assert selection.data_origin == "real"
    assert ctx.record.provenance_entries[0].details["scene_id"] == "LC09_OK"
    assert ctx.record.counts["eligible_scenes"] == 1


def test_fallback_only_when_initial_window_has_no_eligible_scene():
    cloudy = _item("LC09_CLOUDY", cloud=20.0)
    good = _item("LC09_GOOD", cloud=19.9, when="2026-11-20T17:00:00Z")
    selection, catalog, _ = _select([cloudy], [good])
    assert selection.scene_id == "LC09_GOOD"
    assert selection.selected_window == "fallback"
    assert len(catalog.calls) == 2
    assert catalog.calls[1][2]["datetime_range"][0] == "2026-11-12T00:00:00Z"


@pytest.mark.parametrize(
    "bad",
    [
        {"cloud": 20.0},
        {"cloud": None},
        {"platform": "LANDSAT_7"},
        {"geometry": PARTIAL},
        {"geometry": None},
    ],
)
def test_ineligible_scenes_are_discarded(bad):
    kwargs = {"geometry": COVERING, **bad}
    with pytest.raises(PipelineStageError) as info:
        _select([make_item("LC09_BAD", **kwargs)])
    assert info.value.category == "data_unavailable"


def test_no_scene_error_names_area_windows_and_limit_and_is_not_a_network_error():
    with pytest.raises(PipelineStageError) as info:
        _select([], [])
    error = info.value
    assert error.stage == "scene-selection"
    assert error.category == "data_unavailable"
    assert "-105.0" in error.message and "2026-11-26" in error.message
    assert "2026-11-12" in error.message and "20 por cento" in error.message


def test_item_collection_mismatch_is_discarded_and_duplicates_are_merged():
    other = _item("LC09_OTHER")
    other["collection"] = "landsat-c2l2-st"
    first = _item("LC09_DUP", cloud=5.0)
    selection, _, ctx = _select([other, first, dict(first)])
    assert selection.scene_id == "LC09_DUP"
    assert ctx.record.counts["candidate_scenes"] == 2


@pytest.mark.parametrize("missing", ["MTL.json", "lwir11", "qa_pixel"])
def test_chosen_scene_missing_asset_names_the_asset(missing):
    keys = [k for k in ["MTL.json", "lwir11", "red", "nir08", "qa_pixel"] if k != missing]
    with pytest.raises(PipelineStageError) as info:
        _select([_item("LC09_NOASSET", asset_keys=keys)])
    assert info.value.category == "data_unavailable"
    assert missing in info.value.message


def test_processed_collection_is_refused_without_searching():
    catalog = FakeCatalog([])
    selector = LandsatSceneSelector(
        RunContext(config={}, tools=catalog), "geo-stac", collection="landsat-c2l2-st"
    )
    with pytest.raises(PipelineStageError) as info:
        selector.select(AREA, REFERENCE)
    assert info.value.category == "validation"
    assert "ja processado" in info.value.message
    assert catalog.calls == []
