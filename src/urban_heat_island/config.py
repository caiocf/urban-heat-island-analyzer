"""Configuracao: padroes, TOML e CLI (BR1.2, D9), leitura do .env e verificacoes de inicio.

Precedencia: CLI, depois arquivo TOML, depois padrao. Segredos nunca vao para o TOML nem
para a CLI (NFR3.1); so o `.env` (lido aqui, entregue como `SensitiveValue`) os carrega.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

from dotenv import dotenv_values

from urban_heat_island.errors import PipelineStageError
from urban_heat_island.redaction import SensitiveValue, is_sensitive_key
from urban_heat_island.resilience import RetryPolicy, TimeoutPolicy

DEFAULT_BBOX: tuple[float, float, float, float] = (-105.1, 39.6, -104.7, 39.9)
DEFAULT_OUTPUT_DIR = Path("output")
DEFAULT_STAC_URL = "https://landsatlook.usgs.gov/stac-server"
DEFAULT_COLLECTION = "landsat-c2l1"
DEFAULT_ENV_FILE = Path(".env")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")

# Nomes das variaveis de credencial do .env. A confirmacao pela sonda de acesso real (BR3.12)
# esta adiada (ADR-011).
ENV_USGS_TOKEN = "USGS_TOKEN"
CREDENTIAL_ENV_NAMES: tuple[str, ...] = (ENV_USGS_TOKEN,)

_FALSE_VALUES = frozenset({"", "0", "no", "false", "off"})
_INSECURE_KEYS = frozenset({"verify", "verify_tls", "verify_ssl", "insecure", "tls_verify"})

DEFAULT_OVERPASS_URL = "https://overpass-api.de/api/interpreter"

AreaOrigin = Literal["default", "cli_bbox", "cli_geojson", "config", "local_raster"]
Backend = Literal["mcp", "direct"]
VectorBackend = Literal["mcp", "overpass"]

_ALLOWED_TOML: dict[str, frozenset[str]] = {
    "area": frozenset({"bbox", "geojson"}),
    "run": frozenset({"reference_date", "output_dir", "log_level", "env_file"}),
    "policy": frozenset(
        {
            "call_timeout_seconds",
            "max_attempts",
            "initial_delay_seconds",
            "growth_factor",
            "max_delay_seconds",
        }
    ),
    "backend": frozenset({"stac", "raster", "stac_url", "vector", "overpass_url"}),
    "land_cover": frozenset(
        {"tile_size_deg", "max_features", "max_subdivision_depth", "max_requests_per_layer"}
    ),
    "detection": frozenset({"h3_resolution", "min_valid_cells"}),
    "mcp": frozenset({"geo-stac", "geo-raster", "geo-vector"}),
}

H3_RESOLUTION = 9
DEFAULT_MIN_VALID_CELLS = 30


@dataclass(frozen=True)
class McpServerSpec:
    command: str
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class LandCoverSettings:
    """Partes e limites da consulta vetorial (BR6.2). Valores provisorios (ADR-004, ADR-011)."""

    tile_size_deg: float = 0.01
    max_features: int = 2000
    max_subdivision_depth: int = 4
    max_requests_per_layer: int = 2000

    def __post_init__(self) -> None:
        if not 0 < self.tile_size_deg <= 180:
            raise ValueError("tile_size_deg deve ser maior que 0 e no maximo 180")
        if self.max_features < 1:
            raise ValueError("max_features deve ser maior ou igual a 1")
        if self.max_subdivision_depth < 0:
            raise ValueError("max_subdivision_depth deve ser maior ou igual a 0")
        if self.max_requests_per_layer < 1:
            raise ValueError("max_requests_per_layer deve ser maior ou igual a 1")


@dataclass(frozen=True)
class DetectionSettings:
    """Detecao de ilhas de calor (BR7.1, BR7.3). A resolucao H3 e fixa em 9."""

    h3_resolution: int = H3_RESOLUTION
    min_valid_cells: int = DEFAULT_MIN_VALID_CELLS

    def __post_init__(self) -> None:
        if self.h3_resolution != H3_RESOLUTION:
            raise ValueError(f"h3_resolution e fixa em {H3_RESOLUTION}")
        if self.min_valid_cells < 1:
            raise ValueError("min_valid_cells deve ser maior que 0")


@dataclass(frozen=True)
class AppConfig:
    area_bbox: tuple[float, float, float, float] | None
    area_geojson: Path | None
    area_origin: AreaOrigin
    reference_date: date | None
    output_dir: Path
    log_level: str
    timeout_policy: TimeoutPolicy
    retry_policy: RetryPolicy
    stac_backend: Backend
    raster_backend: Backend
    stac_url: str
    env_file: Path
    mcp_servers: Mapping[str, McpServerSpec] = field(default_factory=dict)
    vector_backend: VectorBackend = "mcp"
    overpass_url: str = DEFAULT_OVERPASS_URL
    land_cover: LandCoverSettings = field(default_factory=LandCoverSettings)
    detection: DetectionSettings = field(default_factory=DetectionSettings)

    def to_mapping(self) -> dict[str, object]:
        """Configuracao efetiva, sem segredos, para o RunRecord e o resumo."""
        return {
            "area_bbox": self.area_bbox,
            "area_geojson": None if self.area_geojson is None else str(self.area_geojson),
            "area_origin": self.area_origin,
            "reference_date": (
                None if self.reference_date is None else self.reference_date.isoformat()
            ),
            "output_dir": str(self.output_dir),
            "log_level": self.log_level,
            "call_timeout_seconds": self.timeout_policy.call_timeout_seconds,
            "max_attempts": self.retry_policy.max_attempts,
            "initial_delay_seconds": self.retry_policy.initial_delay_seconds,
            "growth_factor": self.retry_policy.growth_factor,
            "max_delay_seconds": self.retry_policy.max_delay_seconds,
            "stac_backend": self.stac_backend,
            "raster_backend": self.raster_backend,
            "stac_url": self.stac_url,
            "vector_backend": self.vector_backend,
            "overpass_url": self.overpass_url,
            "tile_size_deg": self.land_cover.tile_size_deg,
            "max_features": self.land_cover.max_features,
            "max_subdivision_depth": self.land_cover.max_subdivision_depth,
            "max_requests_per_layer": self.land_cover.max_requests_per_layer,
            "h3_resolution": self.detection.h3_resolution,
            "min_valid_cells": self.detection.min_valid_cells,
        }


def _fail(message: str, field_name: str = "config") -> PipelineStageError:
    return PipelineStageError(
        "config",
        "validation",
        message,
        detail={"field": field_name},
        remediation="Corrija a opcao ou o arquivo de configuracao e execute de novo.",
    )


def parse_reference_date(text: str, today: date | None = None) -> date:
    """BR2.1: formato AAAA-MM-DD e nao posterior a data atual em UTC."""
    current = today or datetime.now(UTC).date()
    try:
        parsed = date.fromisoformat(str(text))
    except ValueError:
        raise _fail(
            f"reference-date: formato invalido '{text}', use AAAA-MM-DD", "reference-date"
        ) from None
    if parsed > current:
        raise _fail(
            f"reference-date: {parsed.isoformat()} e posterior a data atual UTC "
            f"{current.isoformat()}",
            "reference-date",
        )
    return parsed


def _reject_secrets_and_insecure(data: Mapping[str, Any], path: str = "") -> None:
    for key, value in data.items():
        full = f"{path}.{key}" if path else str(key)
        if str(key).lower() in _INSECURE_KEYS:
            raise _fail(f"{full}: desativar a verificacao TLS nao e permitido", full)
        if is_sensitive_key(str(key)):
            raise _fail(
                f"{full}: segredos nao podem ficar no arquivo de configuracao; use o .env", full
            )
        if isinstance(value, Mapping):
            _reject_secrets_and_insecure(value, full)


def load_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError:
        raise _fail(f"arquivo de configuracao nao encontrado: {path}", "config") from None
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise _fail(f"arquivo de configuracao invalido ({path}): {exc}", "config") from None
    _reject_secrets_and_insecure(data)
    for section, body in data.items():
        if section not in _ALLOWED_TOML or not isinstance(body, Mapping):
            raise _fail(f"secao desconhecida na configuracao: {section}", section)
        unknown = set(body) - _ALLOWED_TOML[section]
        if unknown:
            raise _fail(f"{section}: chaves desconhecidas {sorted(unknown)}", section)
    return data


def _bbox(value: object, field_name: str) -> tuple[float, float, float, float]:
    if not isinstance(value, list | tuple) or len(value) != 4:
        raise _fail(f"{field_name}: informe quatro numeros (oeste sul leste norte)", field_name)
    try:
        west, south, east, north = (float(v) for v in value)
    except (TypeError, ValueError):
        raise _fail(f"{field_name}: valores devem ser numericos", field_name) from None
    return (west, south, east, north)


def _backend(value: object, field_name: str) -> Backend:
    if value not in ("mcp", "direct"):
        raise _fail(f"{field_name}: use 'mcp' ou 'direct'", field_name)
    return value  # type: ignore[return-value]


def _vector_backend(value: object, field_name: str) -> VectorBackend:
    if value not in ("mcp", "overpass"):
        raise _fail(f"{field_name}: use 'mcp' ou 'overpass'", field_name)
    return value  # type: ignore[return-value]


def _land_cover_settings(data: Mapping[str, Any]) -> LandCoverSettings:
    defaults = LandCoverSettings()
    try:
        return LandCoverSettings(
            float(data.get("tile_size_deg", defaults.tile_size_deg)),
            int(data.get("max_features", defaults.max_features)),
            int(data.get("max_subdivision_depth", defaults.max_subdivision_depth)),
            int(data.get("max_requests_per_layer", defaults.max_requests_per_layer)),
        )
    except (TypeError, ValueError) as exc:
        raise _fail(f"land_cover: {exc}", "land_cover") from None


def _detection_settings(data: Mapping[str, Any]) -> DetectionSettings:
    defaults = DetectionSettings()
    try:
        return DetectionSettings(
            _strict_int(data.get("h3_resolution", defaults.h3_resolution), "h3_resolution"),
            _strict_int(data.get("min_valid_cells", defaults.min_valid_cells), "min_valid_cells"),
        )
    except (TypeError, ValueError) as exc:
        raise _fail(f"detection: {exc}", "detection") from None


def _strict_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} deve ser um inteiro")
    return value


def _mcp_servers(data: Mapping[str, Any]) -> dict[str, McpServerSpec]:
    servers: dict[str, McpServerSpec] = {}
    for name, spec in data.items():
        if not isinstance(spec, Mapping) or not isinstance(spec.get("command"), str):
            raise _fail(f"mcp.{name}: informe 'command' (texto) e 'args' (lista)", f"mcp.{name}")
        args = spec.get("args", [])
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            raise _fail(f"mcp.{name}.args: deve ser uma lista de textos", f"mcp.{name}.args")
        servers[name] = McpServerSpec(spec["command"], tuple(args))
    return servers


def default_mcp_config_paths() -> list[Path]:
    """Configuracoes de MCP do ambiente (do workspace e do usuario), em ordem de prioridade."""
    return [Path(".kiro/settings/mcp.json"), Path.home() / ".kiro" / "settings" / "mcp.json"]


def discover_mcp_servers(paths: Sequence[Path]) -> dict[str, McpServerSpec]:
    """Le `mcpServers` dos arquivos `mcp.json` do ambiente; o primeiro arquivo vence."""
    servers: dict[str, McpServerSpec] = {}
    for path in paths:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        entries = document.get("mcpServers") if isinstance(document, dict) else None
        if not isinstance(entries, dict):
            continue
        for name, spec in entries.items():
            if name in servers or not isinstance(spec, dict) or spec.get("disabled"):
                continue
            args = spec.get("args", [])
            if isinstance(spec.get("command"), str) and isinstance(args, list):
                servers[name] = McpServerSpec(spec["command"], tuple(str(a) for a in args))
    return servers


def load_config(
    cli: Mapping[str, object] | None = None,
    toml_path: Path | None = None,
    *,
    today: date | None = None,
    mcp_config_paths: Sequence[Path] | None = None,
) -> AppConfig:
    """Resolve a configuracao efetiva: CLI > TOML > padrao. Nada de rede aqui."""
    cli = dict(cli or {})
    data = load_toml(toml_path) if toml_path is not None else {}
    area, run, policy = data.get("area", {}), data.get("run", {}), data.get("policy", {})
    backend = data.get("backend", {})

    cli_bbox, cli_geojson = cli.get("bbox"), cli.get("geojson")
    if cli_bbox is not None and cli_geojson is not None:
        raise _fail("--bbox e --geojson sao mutuamente exclusivos", "bbox/geojson")
    if "bbox" in area and "geojson" in area:
        raise _fail("area.bbox e area.geojson sao mutuamente exclusivos", "area")

    bbox: tuple[float, float, float, float] | None
    geojson: Path | None = None
    if cli_bbox is not None:
        bbox, origin = _bbox(cli_bbox, "bbox"), "cli_bbox"
    elif cli_geojson is not None:
        bbox, geojson, origin = None, Path(str(cli_geojson)), "cli_geojson"
    elif "bbox" in area:
        bbox, origin = _bbox(area["bbox"], "area.bbox"), "config"
    elif "geojson" in area:
        bbox, geojson, origin = None, Path(str(area["geojson"])), "config"
    else:
        bbox, origin = DEFAULT_BBOX, "default"

    ref_text = cli.get("reference_date", run.get("reference_date"))
    reference = None if ref_text is None else parse_reference_date(str(ref_text), today)

    level = str(cli.get("log_level") or run.get("log_level") or "INFO").upper()
    if level not in LOG_LEVELS:
        raise _fail(f"log_level: use um de {LOG_LEVELS}", "log_level")

    def pick(key: str, default: float | int) -> Any:
        return policy.get(key, default)

    try:
        timeout = TimeoutPolicy(float(pick("call_timeout_seconds", 60.0)))
        retry = RetryPolicy(
            int(pick("max_attempts", 3)),
            float(pick("initial_delay_seconds", 1.0)),
            float(pick("growth_factor", 2.0)),
            float(pick("max_delay_seconds", 30.0)),
        )
    except (TypeError, ValueError) as exc:
        raise _fail(f"policy: {exc}", "policy") from None

    return AppConfig(
        area_bbox=bbox,
        area_geojson=geojson,
        area_origin=origin,  # type: ignore[arg-type]
        reference_date=reference,
        output_dir=Path(str(cli.get("output_dir") or run.get("output_dir") or DEFAULT_OUTPUT_DIR)),
        log_level=level,
        timeout_policy=timeout,
        retry_policy=retry,
        stac_backend=_backend(backend.get("stac", "mcp"), "backend.stac"),
        raster_backend=_backend(backend.get("raster", "direct"), "backend.raster"),
        stac_url=str(backend.get("stac_url", DEFAULT_STAC_URL)),
        env_file=Path(str(run.get("env_file", DEFAULT_ENV_FILE))),
        mcp_servers={
            **discover_mcp_servers(
                default_mcp_config_paths() if mcp_config_paths is None else mcp_config_paths
            ),
            **_mcp_servers(data.get("mcp", {})),
        },
        vector_backend=_vector_backend(backend.get("vector", "mcp"), "backend.vector"),
        overpass_url=str(backend.get("overpass_url", DEFAULT_OVERPASS_URL)),
        land_cover=_land_cover_settings(data.get("land_cover", {})),
        detection=_detection_settings(data.get("detection", {})),
    )


def load_credentials(
    env_file: Path, environ: Mapping[str, str] | None = None
) -> dict[str, SensitiveValue]:
    """Le as credenciais do `.env` (e, como reserva, do ambiente) como `SensitiveValue`.

    So os nomes de `CREDENTIAL_ENV_NAMES` sao lidos. O arquivo nao altera `os.environ`.
    """
    environ = environ or {}
    from_file: Mapping[str, str | None] = {}
    if env_file.is_file():
        from_file = dotenv_values(env_file)
    found: dict[str, SensitiveValue] = {}
    for name in CREDENTIAL_ENV_NAMES:
        value = from_file.get(name) or environ.get(name)
        if value:
            found[name] = SensitiveValue(value.strip())
    return found


def missing_credentials(credentials: Mapping[str, SensitiveValue]) -> list[str]:
    return [name for name in CREDENTIAL_ENV_NAMES if name not in credentials]


def check_startup_environment(environ: Mapping[str, str]) -> None:
    """NFR3.4, NFR3.8: recusa TLS inseguro e depuracao do GDAL/curl (que vaza cabecalhos)."""
    unsafe = environ.get("GDAL_HTTP_UNSAFESSL")
    if unsafe is not None and unsafe.strip().lower() not in _FALSE_VALUES:
        raise PipelineStageError(
            "startup",
            "validation",
            "GDAL_HTTP_UNSAFESSL esta ativa: a verificacao TLS nao pode ser desligada",
            detail={"variable": "GDAL_HTTP_UNSAFESSL"},
            remediation="Remova GDAL_HTTP_UNSAFESSL do ambiente e execute de novo.",
        )
    for name in ("CPL_DEBUG", "CURL_VERBOSE"):
        value = environ.get(name)
        if value is not None and value.strip().lower() not in _FALSE_VALUES | {"off"}:
            raise PipelineStageError(
                "startup",
                "validation",
                f"{name} esta ativa: a depuracao pode gravar cabecalhos de autenticacao em log",
                detail={"variable": name},
                remediation=f"Remova {name} do ambiente e execute de novo.",
            )
