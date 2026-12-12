"""Montagem do contexto de execucao: portas escolhidas por configuracao (BR4.4) e log."""

from __future__ import annotations

import logging
import sys
import time
from collections.abc import Mapping
from pathlib import Path

from urban_heat_island.adapters.mcp_client import McpToolClient
from urban_heat_island.adapters.overpass_direct import OverpassDirectSource
from urban_heat_island.adapters.raster_gdal import RasterGdalReader
from urban_heat_island.adapters.stac_direct import StacDirectClient
from urban_heat_island.adapters.vector_mcp import VectorMcpSource
from urban_heat_island.config import ENV_USGS_TOKEN, AppConfig
from urban_heat_island.context import RunContext
from urban_heat_island.errors import PipelineStageError
from urban_heat_island.heat_islands import DetectionResult, HeatIslandDetector
from urban_heat_island.land_cover import STAGE as LAND_COVER_STAGE
from urban_heat_island.land_cover import LandCoverLayer, LandCoverProvider
from urban_heat_island.lst import LstRaster
from urban_heat_island.ports import RasterReaderPort, ToolPort, VectorSourcePort
from urban_heat_island.redaction import RedactingFilter, SensitiveValue

LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
STAC_SERVER = "geo-stac"
STAC_DIRECT_SERVER = "stac-direct"


def build_tools(config: AppConfig) -> ToolPort:
    """MCP por padrao; cliente direto so por configuracao explicita (BR4.4)."""
    timeout = config.timeout_policy.call_timeout_seconds
    if config.stac_backend == "direct":
        return StacDirectClient(config.stac_url, timeout_seconds=timeout)
    return McpToolClient(config.mcp_servers, timeout_seconds=timeout)


def build_vector_source(config: AppConfig) -> VectorSourcePort:
    """geo-vector por padrao; Overpass direta so por configuracao explicita (BR6.1)."""
    timeout = config.timeout_policy.call_timeout_seconds
    if config.vector_backend == "overpass":
        return OverpassDirectSource(config.overpass_url, timeout_seconds=timeout)
    return VectorMcpSource(
        McpToolClient(
            config.mcp_servers,
            timeout_seconds=timeout,
            stage=LAND_COVER_STAGE,
            unconfigured_remediation=(
                "Configure [mcp.geo-vector] com 'command' e 'args' no arquivo TOML ou no "
                'mcp.json, ou escolha a Overpass com [backend] vector = "overpass".'
            ),
        )
    )


def build_land_cover_provider(config: AppConfig) -> LandCoverProvider:
    """Ajuda para U5: provedor de uso do solo com a fonte real escolhida (nao chamado em U1)."""
    return LandCoverProvider(build_vector_source(config), config.land_cover)


def build_demo_land_cover_provider(config: AppConfig) -> LandCoverProvider:
    """Ajuda para U5: provedor com a fonte sintetica rotulada, so no `--demo-synthetic`."""
    from urban_heat_island.demo_synthetic import SyntheticVectorSource

    return LandCoverProvider(SyntheticVectorSource(), config.land_cover)


def build_heat_island_detector(config: AppConfig) -> HeatIslandDetector:
    """Detector de ilhas de calor com a configuracao `[detection]` (U3, calculo local)."""
    return HeatIslandDetector(config.detection)


def detect_heat_islands(
    config: AppConfig, lst: LstRaster, land_cover: LandCoverLayer, context: RunContext
) -> DetectionResult | None:
    """Chama a deteccao depois de U1 e U2; sem pixel valido nao ha o que detectar (BR7.10).

    Com entrada sintetica (`--demo-synthetic`) o resultado sai com `data_origin=synthetic` e o
    rotulo `DetectionResult.label` (ADR-011).
    """
    if not lst.statistics_available:
        return None
    result = build_heat_island_detector(config).detect(lst, land_cover, context)
    if result.label is not None:
        context.logger.warning("ilhas de calor: %s", result.label)
    return result


def stac_server_name(config: AppConfig) -> str:
    return STAC_DIRECT_SERVER if config.stac_backend == "direct" else STAC_SERVER


def build_raster(config: AppConfig, credentials: Mapping[str, SensitiveValue]) -> RasterReaderPort:
    if config.raster_backend != "direct":
        raise PipelineStageError(
            "startup",
            "validation",
            "o leitor de raster por MCP (geo-raster) nao carrega as credenciais do USGS e nao e "
            "suportado nesta versao",
            remediation='Use [backend] raster = "direct" (padrao) no arquivo de configuracao.',
        )
    return RasterGdalReader(
        credentials.get(ENV_USGS_TOKEN), timeout_seconds=config.timeout_policy.call_timeout_seconds
    )


def build_context(config: AppConfig, credentials: Mapping[str, SensitiveValue]) -> RunContext:
    return RunContext(
        config=config.to_mapping(),
        timeout_policy=config.timeout_policy,
        retry_policy=config.retry_policy,
        tools=build_tools(config),
        raster=build_raster(config, credentials),
    )


def _formatter() -> logging.Formatter:
    formatter = logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%dT%H:%M:%SZ")
    formatter.converter = time.gmtime
    return formatter


def configure_logging(level: str, log_file: Path | None = None) -> logging.Handler | None:
    """stderr sempre; arquivo so quando pedido. Todo registro passa por `redact_text`."""
    logger = logging.getLogger("urban_heat_island")
    logger.setLevel(level)
    logger.propagate = False
    for handler in list(logger.handlers):
        if getattr(handler, "_uhi", False):
            logger.removeHandler(handler)
    redactor = RedactingFilter()
    stderr = logging.StreamHandler(sys.stderr)
    stderr._uhi = True  # type: ignore[attr-defined]
    stderr.addFilter(redactor)
    stderr.setFormatter(_formatter())
    logger.addHandler(stderr)
    if log_file is None:
        return None
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler._uhi = True  # type: ignore[attr-defined]
    file_handler.addFilter(redactor)
    file_handler.setFormatter(_formatter())
    logger.addHandler(file_handler)
    return file_handler
