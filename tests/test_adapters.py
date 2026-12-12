"""Testes dos adaptadores sem rede: STAC direto, MCP, leitor GDAL e classificacao de erros."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from helpers import make_item
from urban_heat_island.adapters.http_errors import (
    category_for_status,
    extract_http_status,
    tool_error_from_gdal,
)
from urban_heat_island.adapters.mcp_client import McpToolClient, parse_tool_result
from urban_heat_island.adapters.raster_gdal import RasterGdalReader
from urban_heat_island.adapters.stac_direct import StacDirectClient
from urban_heat_island.config import McpServerSpec
from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.redaction import SensitiveUrl, SensitiveValue, clear_registered_secrets

TOKEN = "tok-secret-abcdef-123456"
SEARCH_ARGS = {
    "bbox": [-105.0, 39.74, -104.96, 39.78],
    "datetime_range": ["2026-11-01T00:00:00Z", "2026-12-11T23:59:59Z"],
    "collections": ["landsat-c2l1"],
    "limit": 5,
}


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


# --- classificacao de erros ------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (401, "authentication"),
        (403, "authentication"),
        (429, "upstream"),
        (500, "upstream"),
        (503, "upstream"),
        (504, "upstream"),
        (400, "validation"),
        (404, "validation"),
    ],
)
def test_status_to_category(status, category):
    assert category_for_status(status) == category


@pytest.mark.parametrize(
    ("message", "status"),
    [
        ("HTTP response code: 503", 503),
        ("CPLE_HttpResponse: HTTP response code on https://x/y.TIF: 403", 403),
        ("status: 404 not found", 404),
        ("sem codigo nenhum", None),
    ],
)
def test_extract_http_status_from_recorded_gdal_messages(message, status):
    assert extract_http_status(message) == status


def test_gdal_messages_are_classified():
    assert tool_error_from_gdal("HTTP response code: 503").category == "upstream"
    assert tool_error_from_gdal("HTTP response code: 401").category == "authentication"
    too_small = tool_error_from_gdal("asset is too small to be a valid TIFF")
    assert too_small.category == "unavailable" and too_small.retryable
    assert tool_error_from_gdal("Connection timed out after 60000 ms").category == "network"
    assert (
        tool_error_from_gdal(
            "'/vsicurl/https://x/a.TIF' not recognized as a supported file format."
        ).category
        == "unavailable"
    )


# --- STAC direto -----------------------------------------------------------------------


def _stac(handler) -> StacDirectClient:
    return StacDirectClient(
        "https://stac.example/stac-server/", transport=httpx.MockTransport(handler)
    )


def test_stac_direct_search_posts_expected_body_and_returns_items():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["body"] = str(request.url), json.loads(request.content)
        return httpx.Response(200, json={"features": [make_item()]})

    result = _stac(handler).call("stac-direct", "stac_search_multi", SEARCH_ARGS)
    assert seen["url"] == "https://stac.example/stac-server/search"
    assert seen["body"]["datetime"] == "2026-11-01T00:00:00Z/2026-12-11T23:59:59Z"
    assert seen["body"]["collections"] == ["landsat-c2l1"] and seen["body"]["limit"] == 5
    assert len(result["items"]) == 1 and result["partial"] is False


def test_stac_direct_list_collections():
    client = _stac(lambda r: httpx.Response(200, json={"collections": [{"id": "landsat-c2l1"}]}))
    assert (
        client.call("stac-direct", "list_collections", {})["collections"][0]["id"] == "landsat-c2l1"
    )


@pytest.mark.parametrize(
    ("response", "category"),
    [
        (httpx.Response(503), "upstream"),
        (httpx.Response(404), "validation"),
        (httpx.Response(200, text="<html>"), "unavailable"),
        (httpx.Response(200, json=[1, 2]), "unavailable"),
        (httpx.Response(200, json={"sem": "features"}), "unavailable"),
    ],
)
def test_stac_direct_errors(response, category):
    with pytest.raises(ToolError) as info:
        _stac(lambda r: response).call("stac-direct", "stac_search", SEARCH_ARGS)
    assert info.value.category == category


def test_stac_direct_network_error_and_bad_arguments():
    def boom(request):
        raise httpx.ConnectError("recusada")

    with pytest.raises(ToolError) as net:
        _stac(boom).call("stac-direct", "stac_search", SEARCH_ARGS)
    assert net.value.category == "network"
    with pytest.raises(ToolError):
        _stac(boom).call(
            "stac-direct", "stac_search", {"bbox": [1, 2], "datetime_range": ["a", "b"]}
        )
    with pytest.raises(ToolError):
        _stac(boom).call(
            "stac-direct", "stac_search", {"bbox": [1, 2, 3, 4], "datetime_range": ["a"]}
        )
    with pytest.raises(ToolError):
        _stac(boom).call("stac-direct", "ferramenta_estranha", {})


# --- MCP -------------------------------------------------------------------------------


def test_parse_tool_result_variants():
    structured = SimpleNamespace(is_error=False, content=[], structured_content={"items": [1]})
    assert parse_tool_result(structured, server="s", tool="t") == {"items": [1]}
    wrapped = SimpleNamespace(is_error=False, content=[], structured_content={"result": {"a": 1}})
    assert parse_tool_result(wrapped, server="s", tool="t") == {"a": 1}
    text = SimpleNamespace(
        is_error=False, content=[SimpleNamespace(text='{"items": []}')], structured_content=None
    )
    assert parse_tool_result(text, server="s", tool="t") == {"items": []}


def test_parse_tool_result_errors():
    bad = SimpleNamespace(is_error=True, content=[SimpleNamespace(text="ValidationError: bbox")])
    with pytest.raises(ToolError) as info:
        parse_tool_result(bad, server="s", tool="t")
    assert info.value.category == "validation"
    empty = SimpleNamespace(
        is_error=False, content=[SimpleNamespace(text="nao e json")], structured_content=None
    )
    with pytest.raises(ToolError):
        parse_tool_result(empty, server="s", tool="t")


def test_mcp_client_unconfigured_server_is_actionable():
    with pytest.raises(PipelineStageError) as info:
        McpToolClient({}).call("geo-stac", "stac_search_multi", {})
    assert "direct" in info.value.remediation


def test_mcp_client_maps_failures(monkeypatch):
    client = McpToolClient({"geo-stac": McpServerSpec("nao-existe-xyz")}, timeout_seconds=5)
    with pytest.raises(ToolError) as info:
        client.call("geo-stac", "stac_search_multi", {})
    assert info.value.category == "unavailable"

    async def slow(self, *args, **kwargs):
        import asyncio

        await asyncio.sleep(1)

    monkeypatch.setattr(McpToolClient, "_call", slow)
    with pytest.raises(ToolError) as timeout:
        McpToolClient({"geo-stac": McpServerSpec("x")}, timeout_seconds=0.01).call(
            "geo-stac", "t", {}
        )
    assert timeout.value.category == "network"


# --- leitor de raster ------------------------------------------------------------------


@pytest.fixture
def tif(tmp_path):
    path = tmp_path / "band.TIF"
    data = (np.arange(64 * 64, dtype=np.uint16) % 60000).reshape(1, 64, 64)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=64,
        width=64,
        count=1,
        dtype="uint16",
        crs="EPSG:32613",
        transform=from_origin(500000, 4400000, 30, 30),
    ) as dst:
        dst.write(data)
    return path, data


def test_read_window_returns_requested_pixels(tif):
    path, data = tif
    reader = RasterGdalReader(SensitiveValue(TOKEN))
    out = reader.read_window(
        SensitiveUrl(str(path)), {"col_off": 4, "row_off": 8, "width": 16, "height": 16}, [1]
    )
    assert out.shape == (1, 16, 16)
    assert np.array_equal(out, data[:, 8:24, 4:20])


def test_read_window_errors_are_tool_errors_without_token(tif, tmp_path):
    path, _ = tif
    reader = RasterGdalReader(SensitiveValue(TOKEN))
    with pytest.raises(ToolError):
        reader.read_window(
            SensitiveUrl(str(tmp_path / "nao-existe.TIF")),
            {"col_off": 0, "row_off": 0, "width": 4, "height": 4},
            [1],
        )
    with pytest.raises(ToolError) as bad_window:
        reader.read_window(SensitiveUrl(str(path)), {"col_off": 0}, [1])
    assert bad_window.value.category == "validation"
    with pytest.raises(ToolError) as outside:
        reader.read_window(
            SensitiveUrl(str(path)), {"col_off": 500, "row_off": 500, "width": 4, "height": 4}, [1]
        )
    assert TOKEN not in str(outside.value)


def _reader(handler, token=TOKEN) -> RasterGdalReader:
    return RasterGdalReader(
        SensitiveValue(token) if token else None, transport=httpx.MockTransport(handler)
    )


def test_fetch_text_sends_bearer_and_returns_body():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, text="{}")

    assert (
        _reader(handler).fetch_text(SensitiveUrl("https://landsatlook.usgs.gov/a_MTL.json")) == "{}"
    )
    assert seen["auth"] == f"Bearer {TOKEN}"


def test_fetch_text_redirect_to_login_is_authentication_error():
    def handler(request):
        return httpx.Response(302, headers={"location": "https://ers.cr.usgs.gov/?redirect_url=x"})

    with pytest.raises(ToolError) as info:
        _reader(handler).fetch_text(SensitiveUrl("https://landsatlook.usgs.gov/a"))
    assert info.value.category == "authentication" and TOKEN not in str(info.value)


def test_fetch_text_does_not_forward_token_to_other_hosts():
    seen = []

    def handler(request):
        seen.append((request.url.host, request.headers.get("authorization")))
        if request.url.host == "landsatlook.usgs.gov":
            return httpx.Response(302, headers={"location": "https://cdn.example/file"})
        return httpx.Response(200, text="ok")

    assert _reader(handler).fetch_text(SensitiveUrl("https://landsatlook.usgs.gov/a")) == "ok"
    assert seen == [("landsatlook.usgs.gov", f"Bearer {TOKEN}"), ("cdn.example", None)]


@pytest.mark.parametrize(
    ("status", "category"), [(403, "authentication"), (503, "upstream"), (404, "validation")]
)
def test_fetch_text_status_errors(status, category):
    with pytest.raises(ToolError) as info:
        _reader(lambda r: httpx.Response(status)).fetch_text(SensitiveUrl("https://h.example/a"))
    assert info.value.category == category and info.value.http_status == status


def test_fetch_text_network_error_and_redirect_loop_and_no_token():
    def boom(request):
        raise httpx.ReadTimeout("lento")

    with pytest.raises(ToolError) as net:
        _reader(boom).fetch_text(SensitiveUrl("https://h.example/a"))
    assert net.value.category == "network"

    def loop(request):
        return httpx.Response(302, headers={"location": "https://h.example/b"})

    with pytest.raises(ToolError) as redirects:
        _reader(loop).fetch_text(SensitiveUrl("https://h.example/a"))
    assert redirects.value.category == "unavailable"

    seen = {}

    def anonymous(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, text="x")

    _reader(anonymous, token=None).fetch_text(SensitiveUrl("https://h.example/a"))
    assert seen["auth"] is None
