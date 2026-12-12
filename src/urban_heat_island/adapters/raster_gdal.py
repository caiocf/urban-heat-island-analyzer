"""Leitura autenticada de ativos Landsat: `fetch_text` (httpx) e `read_window` (rasterio/GDAL).

Autenticacao do LandsatLook (HIPOTESE, ainda nao validada pela sonda real, ADR-011): cabecalho
`Authorization: Bearer <token>` com o Application Token da conta USGS ERS. Sem o cabecalho, o
servidor responde 302 para a pagina de login `ers.cr.usgs.gov`, o que aqui e classificado como
`authentication`.

O token vai so em `GDAL_HTTP_HEADERS` dentro de um `rasterio.Env` de escopo de bloco e no
cabecalho do `httpx`. Nunca vai para URL, arquivo ou ambiente do processo (NFR3.8).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
import numpy as np
import rasterio
from rasterio.errors import RasterioError
from rasterio.windows import Window

from urban_heat_island.adapters.http_errors import (
    tool_error_from_gdal,
    tool_error_from_httpx,
    tool_error_from_status,
)
from urban_heat_island.errors import ToolError
from urban_heat_island.redaction import SensitiveUrl, SensitiveValue, redact_text

SERVER_NAME = "raster-gdal"
LOGIN_HOST = "ers.cr.usgs.gov"
MAX_REDIRECTS = 5
WINDOW_KEYS = ("col_off", "row_off", "width", "height")


class RasterGdalReader:
    def __init__(
        self,
        token: SensitiveValue | None,
        *,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._token = token
        self._timeout = timeout_seconds
        self._transport = transport

    # --- texto (MTL) -----------------------------------------------------------------------

    def fetch_text(self, asset_href: SensitiveUrl) -> str:
        """Baixa o texto de um ativo com a autenticacao; redirecionamentos manuais e seguros."""
        url = asset_href.reveal()
        origin_host = urlsplit(url).hostname
        try:
            with httpx.Client(
                timeout=self._timeout, transport=self._transport, follow_redirects=False
            ) as client:
                for _ in range(MAX_REDIRECTS + 1):
                    host = urlsplit(url).hostname
                    headers = self._auth_headers() if host == origin_host else {}
                    response = client.get(url, headers=headers)
                    if response.is_redirect:
                        target = urljoin(url, response.headers.get("location", ""))
                        if urlsplit(target).hostname == LOGIN_HOST:
                            raise ToolError(
                                "authentication",
                                "o servidor redirecionou para o login do USGS (ers.cr.usgs.gov): "
                                "token ausente, invalido ou expirado",
                                server=SERVER_NAME,
                                tool="fetch_text",
                                http_status=response.status_code,
                            )
                        url = target
                        continue
                    break
                else:
                    raise ToolError(
                        "unavailable",
                        "redirecionamentos demais",
                        server=SERVER_NAME,
                        tool="fetch_text",
                    )
        except httpx.HTTPError as exc:
            raise tool_error_from_httpx(exc, server=SERVER_NAME, tool="fetch_text") from None
        if response.status_code >= 400:
            raise tool_error_from_status(
                response.status_code, response.reason_phrase, server=SERVER_NAME, tool="fetch_text"
            )
        return response.text

    def _auth_headers(self) -> dict[str, str]:
        if self._token is None:
            return {}
        return {"Authorization": f"Bearer {self._token.reveal()}"}

    # --- pixels ----------------------------------------------------------------------------

    def read_window(
        self,
        asset_href: SensitiveUrl,
        window: Mapping[str, int | float],
        bands: Sequence[int],
    ) -> np.ndarray:
        missing = [key for key in WINDOW_KEYS if key not in window]
        if missing:
            raise ToolError(
                "validation",
                f"janela sem os campos {missing}",
                server=SERVER_NAME,
                tool="read_window",
            )
        win = Window(
            int(window["col_off"]),
            int(window["row_off"]),
            int(window["width"]),
            int(window["height"]),
        )
        options: dict[str, Any] = {
            "GDAL_HTTP_TIMEOUT": str(int(self._timeout)),
            "GDAL_HTTP_CONNECTTIMEOUT": str(int(self._timeout)),
            "GDAL_HTTP_MAX_RETRY": "0",
            "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
            "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif,.TIF,.tiff",
            # O rasterio nao expoe VSICurlClearCache: sem cache HTTP entre tentativas, uma falha
            # antiga nunca e devolvida de novo (reliability-design.md, item 3).
            "CPL_VSIL_CURL_NON_CACHED": "/vsicurl/https://",
        }
        if self._token is not None:
            options["GDAL_HTTP_HEADERS"] = f"Authorization: Bearer {self._token.reveal()}"
        try:
            with rasterio.Env(**options), rasterio.open(asset_href.reveal()) as src:
                data = src.read(list(bands), window=win, boundless=False)
        except (RasterioError, OSError) as exc:
            raise tool_error_from_gdal(redact_text(str(exc)), server=SERVER_NAME) from None
        if data.shape[-2:] != (win.height, win.width):
            raise ToolError(
                "validation",
                f"a janela pedida {(win.height, win.width)} esta fora do raster "
                f"(lido {data.shape[-2:]})",
                server=SERVER_NAME,
                tool="read_window",
            )
        return data
