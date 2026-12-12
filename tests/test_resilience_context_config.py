"""Testes de `resilience`, `context` e `config` (BR4.1, BR4.2, BR4.5, BR4.7, NFR3.4, NFR3.8)."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from urban_heat_island.config import (
    DEFAULT_BBOX,
    check_startup_environment,
    load_config,
    load_credentials,
    missing_credentials,
    parse_reference_date,
)
from urban_heat_island.context import RunContext, make_run_id, peak_memory_mb
from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.redaction import SensitiveUrl, clear_registered_secrets
from urban_heat_island.resilience import (
    RetryPolicy,
    TimeoutPolicy,
    backoff_delay,
    call_with_policy,
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


def _flaky(failures: list[ToolError], result: str = "ok"):
    calls = {"n": 0}

    def op(timeout: float) -> str:
        calls["n"] += 1
        if failures:
            raise failures.pop(0)
        return result

    return op, calls


# --- resilience ------------------------------------------------------------------------


def test_backoff_is_growing_and_capped():
    policy = RetryPolicy(
        max_attempts=6, initial_delay_seconds=1.0, growth_factor=2.0, max_delay_seconds=5
    )
    assert [backoff_delay(policy, n) for n in range(1, 6)] == [1.0, 2.0, 4.0, 5.0, 5.0]


def test_retry_succeeds_after_transient_errors_without_real_sleep(fake_clock):
    op, calls = _flaky([ToolError("network", "x"), ToolError("upstream", "y")])
    result = call_with_policy(
        op,
        timeout_policy=TimeoutPolicy(10),
        retry_policy=RetryPolicy(),
        name="op",
        stage="scene-selection",
        sleep=fake_clock.sleep,
    )
    assert result == "ok" and calls["n"] == 3
    assert fake_clock.sleeps == [1.0, 2.0]


@pytest.mark.parametrize("category", ["authentication", "validation"])
def test_non_retryable_categories_fail_immediately(category, fake_clock):
    op, calls = _flaky([ToolError(category, "negado", http_status=403)])
    with pytest.raises(PipelineStageError) as info:
        call_with_policy(
            op,
            timeout_policy=TimeoutPolicy(),
            retry_policy=RetryPolicy(),
            name="op",
            stage="lst",
            sleep=fake_clock.sleep,
        )
    assert calls["n"] == 1 and fake_clock.sleeps == []
    assert info.value.category == category and info.value.detail["http_status"] == "403"


def test_attempts_exhausted_names_stage_and_maps_category(fake_clock):
    failures = [ToolError("network", "queda")] * 5
    op, calls = _flaky(failures)
    with pytest.raises(PipelineStageError) as info:
        call_with_policy(
            op,
            timeout_policy=TimeoutPolicy(),
            retry_policy=RetryPolicy(max_attempts=3),
            name="geo-stac.search",
            stage="scene-selection",
            sleep=fake_clock.sleep,
        )
    assert calls["n"] == 3 and len(fake_clock.sleeps) == 2
    assert info.value.stage == "scene-selection"
    assert info.value.category == "source_unavailable"
    assert "geo-stac.search" in info.value.message


def test_unexpected_exception_becomes_internal_error(fake_clock):
    def op(timeout: float) -> str:
        raise ZeroDivisionError("boom")

    with pytest.raises(PipelineStageError) as info:
        call_with_policy(
            op,
            timeout_policy=TimeoutPolicy(),
            retry_policy=RetryPolicy(),
            name="op",
            stage="lst",
            sleep=fake_clock.sleep,
        )
    assert info.value.category == "internal"


@pytest.mark.parametrize(
    "factory",
    [
        lambda: TimeoutPolicy(0),
        lambda: RetryPolicy(max_attempts=0),
        lambda: RetryPolicy(initial_delay_seconds=-1),
        lambda: RetryPolicy(growth_factor=0.5),
        lambda: RetryPolicy(initial_delay_seconds=5, max_delay_seconds=1),
    ],
)
def test_invalid_policies_are_rejected(factory):
    with pytest.raises(ValueError):
        factory()


# --- context ---------------------------------------------------------------------------


def test_run_id_format_and_uniqueness():
    moment = datetime(2026, 12, 11, 10, 30, 5, tzinfo=UTC)
    first, second = make_run_id(moment), make_run_id(moment)
    assert first.startswith("20261211T103005Z-") and len(first) == len("20261211T103005Z-") + 8
    assert first != second


def test_step_uses_monotonic_clock_and_records_on_failure(fake_clock):
    ctx = RunContext(config={}, monotonic=fake_clock.monotonic, sleep=fake_clock.sleep)
    with ctx.step("aoi"):
        fake_clock.sleep(2.5)
    with pytest.raises(RuntimeError), ctx.step("lst"):
        fake_clock.sleep(1.0)
        raise RuntimeError("falha")
    assert ctx.record.step_timings == {"aoi": 2.5, "lst": 1.0}
    assert ctx.total_duration_seconds() == 3.5


def test_duration_is_never_negative():
    ticks = iter([10.0, 5.0, 4.0, 3.0, 2.0, 1.0])
    ctx = RunContext(config={}, monotonic=lambda: next(ticks))
    with ctx.step("x"):
        pass
    assert ctx.record.step_timings["x"] == 0.0
    assert ctx.total_duration_seconds() == 0.0


def test_provenance_is_sanitized_and_ordered():
    ctx = RunContext(config={"token": "abc12345"})
    url = SensitiveUrl("https://host.example/a/b.TIF?X-Amz-Signature=topsecret99&x=1")
    entry = ctx.record_provenance(
        step="lst",
        source_kind="landsat_asset",
        source_name="USGS",
        reference=url,
        details={"Authorization": "Bearer abcdefgh1234", "scene": "LC09"},
    )
    assert entry.reference == "https://host.example/a/b.TIF"
    assert entry.details["scene"] == "LC09"
    assert "abcdefgh1234" not in str(entry.details)
    assert ctx.config["token"] == "***"
    ctx.record_provenance(step="aoi", source_kind="configuration", source_name="n", reference="r")
    assert [e.entry_id[-4:] for e in ctx.record.provenance_entries] == ["p001", "p002"]


def test_dependency_status_roundtrip_and_unknown_default():
    ctx = RunContext(config={})
    assert ctx.dependency_status("mtl").available is False
    ctx.record_dependency_status("mtl", "external_dataset", True, "Bearer abcdefgh1234 lido")
    status = ctx.dependency_status("mtl")
    assert status.available and "abcdefgh1234" not in status.detail


def test_ports_missing_raise_internal_error():
    ctx = RunContext(config={})
    with pytest.raises(PipelineStageError) as info:
        ctx.call_tool("geo-stac", "stac_search", {}, stage="scene-selection")
    assert info.value.category == "internal"
    with pytest.raises(PipelineStageError):
        ctx.fetch_text(SensitiveUrl("https://x/y"), stage="lst")


def test_context_wraps_port_calls_with_policy(fake_clock):
    class Tools:
        def __init__(self) -> None:
            self.n = 0

        def call(self, server, tool, arguments):
            self.n += 1
            if self.n < 2:
                raise ToolError("network", "queda")
            return {"ok": True}

    ctx = RunContext(config={}, tools=Tools(), sleep=fake_clock.sleep)
    assert ctx.call_tool("s", "t", {}, stage="scene-selection") == {"ok": True}
    assert fake_clock.sleeps == [1.0]


def test_peak_memory_and_log_adapter(caplog):
    ctx = RunContext(config={})
    with caplog.at_level(logging.INFO, logger="urban_heat_island"):
        ctx.record_peak_memory()
        ctx.logger.info("ola")
    assert peak_memory_mb() > 0
    assert ctx.record.counts["peak_memory_mb"] > 0
    assert any(f"run_id={ctx.run_id}" in r.getMessage() for r in caplog.records)


# --- config ----------------------------------------------------------------------------


def test_defaults_use_denver_and_default_origin():
    cfg = load_config()
    assert cfg.area_bbox == DEFAULT_BBOX and cfg.area_origin == "default"
    assert cfg.timeout_policy.call_timeout_seconds == 60.0 and cfg.retry_policy.max_attempts == 3
    assert cfg.stac_backend == "mcp" and cfg.raster_backend == "direct"
    assert cfg.output_dir == Path("output")


def test_precedence_cli_then_toml_then_default(tmp_path):
    toml = tmp_path / "c.toml"
    toml.write_text(
        '[area]\nbbox = [-1.0, -2.0, 3.0, 4.0]\n[run]\nlog_level = "debug"\noutput_dir = "saida"\n'
        '[policy]\nmax_attempts = 5\n[backend]\nstac = "direct"\n',
        encoding="utf-8",
    )
    from_toml = load_config({}, toml)
    assert from_toml.area_bbox == (-1.0, -2.0, 3.0, 4.0) and from_toml.area_origin == "config"
    assert from_toml.log_level == "DEBUG" and from_toml.retry_policy.max_attempts == 5
    assert from_toml.stac_backend == "direct" and from_toml.output_dir == Path("saida")
    cli = load_config({"bbox": [0, 0, 1, 1], "output_dir": "cli-out"}, toml)
    assert cli.area_bbox == (0.0, 0.0, 1.0, 1.0) and cli.area_origin == "cli_bbox"
    assert cli.output_dir == Path("cli-out")


def test_bbox_and_geojson_together_is_invalid():
    with pytest.raises(PipelineStageError) as info:
        load_config({"bbox": [0, 0, 1, 1], "geojson": "a.json"})
    assert "mutuamente exclusivos" in info.value.message


@pytest.mark.parametrize(
    "body",
    [
        '[policy]\napi_token = "x1234567"\n',
        '[run]\npassword = "x"\n',
        "[backend]\nverify_tls = false\n",
        "[desconhecida]\na = 1\n",
        "[run]\nchave_desconhecida = 1\n",
        "isto nao e toml [[[",
    ],
)
def test_toml_rejects_secrets_insecure_unknown_and_invalid(tmp_path, body):
    toml = tmp_path / "c.toml"
    toml.write_text(body, encoding="utf-8")
    with pytest.raises(PipelineStageError) as info:
        load_config({}, toml)
    assert info.value.category == "validation"
    assert "x1234567" not in info.value.message


def test_missing_toml_and_bad_values(tmp_path):
    with pytest.raises(PipelineStageError):
        load_config({}, tmp_path / "nao-existe.toml")
    with pytest.raises(PipelineStageError):
        load_config({"bbox": [1, 2, 3]})
    with pytest.raises(PipelineStageError):
        load_config({"bbox": ["a", 1, 2, 3]})
    with pytest.raises(PipelineStageError):
        load_config({"log_level": "barulhento"})


def test_policy_invalid_values_are_validation_errors(tmp_path):
    toml = tmp_path / "c.toml"
    toml.write_text("[policy]\nmax_attempts = 0\n", encoding="utf-8")
    with pytest.raises(PipelineStageError):
        load_config({}, toml)


def test_reference_date_rules():
    today = date(2026, 12, 11)
    assert parse_reference_date("2026-12-11", today) == today
    with pytest.raises(PipelineStageError) as bad:
        parse_reference_date("11/12/2026", today)
    assert "reference-date" in bad.value.message
    with pytest.raises(PipelineStageError) as future:
        parse_reference_date("2026-12-12", today)
    assert "posterior" in future.value.message


def test_mcp_server_config_validation(tmp_path):
    toml = tmp_path / "c.toml"
    toml.write_text('[mcp.geo-stac]\ncommand = "uvx"\nargs = ["geo-stac"]\n', encoding="utf-8")
    cfg = load_config({}, toml)
    assert cfg.mcp_servers["geo-stac"].args == ("geo-stac",)
    toml.write_text("[mcp.geo-stac]\nargs = []\n", encoding="utf-8")
    with pytest.raises(PipelineStageError):
        load_config({}, toml)
    assert "token" not in " ".join(str(v) for v in cfg.to_mapping())


def test_mcp_servers_discovered_from_environment_files_toml_overrides(tmp_path):
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    first.write_text(
        '{"mcpServers": {"geo-stac": {"command": "/x/geo-stac", "args": []},'
        ' "off": {"command": "y", "disabled": true}}}',
        encoding="utf-8",
    )
    second.write_text(
        '{"mcpServers": {"geo-stac": {"command": "/outro"}, "geo-raster": {"command": "r"}}}',
        encoding="utf-8",
    )
    cfg = load_config({}, mcp_config_paths=[first, second, tmp_path / "ausente.json"])
    assert cfg.mcp_servers["geo-stac"].command == "/x/geo-stac"
    assert cfg.mcp_servers["geo-raster"].command == "r" and "off" not in cfg.mcp_servers
    toml = tmp_path / "c.toml"
    toml.write_text('[mcp.geo-stac]\ncommand = "do-toml"\n', encoding="utf-8")
    assert (
        load_config({}, toml, mcp_config_paths=[first]).mcp_servers["geo-stac"].command == "do-toml"
    )
    first.write_text("nao e json", encoding="utf-8")
    assert load_config({}, mcp_config_paths=[first]).mcp_servers == {}


def test_credentials_from_env_file_are_sensitive_and_names_listed(tmp_path):
    env = tmp_path / ".env"
    env.write_text("USGS_TOKEN=tok-abcdef-123456\nOUTRA=1\n", encoding="utf-8")
    creds = load_credentials(env, {})
    assert creds["USGS_TOKEN"].reveal() == "tok-abcdef-123456"
    assert "tok-abcdef-123456" not in repr(creds) and "tok-abcdef-123456" not in str(creds)
    assert missing_credentials(creds) == []


def test_credentials_missing_file_and_environment_fallback(tmp_path):
    assert missing_credentials(load_credentials(tmp_path / ".env", {})) == ["USGS_TOKEN"]
    creds = load_credentials(tmp_path / ".env", {"USGS_TOKEN": "x1234567"})
    assert missing_credentials(creds) == []
    assert set(creds) == {"USGS_TOKEN"}


@pytest.mark.parametrize(
    "env",
    [
        {"GDAL_HTTP_UNSAFESSL": "YES"},
        {"GDAL_HTTP_UNSAFESSL": "1"},
        {"CPL_DEBUG": "ON"},
        {"CURL_VERBOSE": "1"},
    ],
)
def test_unsafe_environment_is_refused(env):
    with pytest.raises(PipelineStageError) as info:
        check_startup_environment(env)
    assert info.value.stage == "startup"


def test_safe_environment_is_accepted():
    check_startup_environment({"GDAL_HTTP_UNSAFESSL": "NO", "CPL_DEBUG": "OFF", "PATH": "/bin"})
