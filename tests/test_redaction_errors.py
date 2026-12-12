"""Testes de `redaction` e `errors` (BR4.3, NFR3.1, NFR3.3): valor-isca em todas as saidas."""

from __future__ import annotations

import io
import json
import logging
import pickle

import pytest

from urban_heat_island.errors import PipelineStageError, ToolError
from urban_heat_island.redaction import (
    MASK,
    RedactingFilter,
    SensitiveUrl,
    SensitiveValue,
    clear_registered_secrets,
    redact_mapping,
    redact_text,
    sanitize_url,
)

DECOY = "decoy-S3cr3t-Value-12345"


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registered_secrets()
    yield
    clear_registered_secrets()


def test_sensitive_value_masks_repr_str_format():
    secret = SensitiveValue(DECOY)
    assert DECOY not in repr(secret)
    assert DECOY not in str(secret)
    assert DECOY not in f"{secret}"
    assert DECOY not in f"{secret!r:>20}"
    assert DECOY not in "%s %r" % (secret, secret)  # noqa: UP031
    assert secret.reveal() == DECOY


def test_sensitive_value_cannot_be_pickled_or_json_dumped():
    secret = SensitiveValue(DECOY)
    with pytest.raises(TypeError):
        pickle.dumps(secret)
    with pytest.raises(TypeError):
        json.dumps({"k": secret})


def test_decoy_in_exception_message_is_masked():
    SensitiveValue(DECOY)
    err = PipelineStageError("lst", "authentication", f"falha com {DECOY}", remediation=DECOY)
    assert DECOY not in str(err)
    assert DECOY not in err.message
    assert DECOY not in err.remediation
    tool_err = ToolError("network", f"erro {DECOY}", server="s", tool="t")
    assert DECOY not in str(tool_err)


def test_decoy_in_detail_and_metadata_mapping():
    SensitiveValue(DECOY)
    err = PipelineStageError(
        "lst", "internal", "x", detail={"Authorization": f"Bearer {DECOY}", "nota": DECOY}
    )
    assert DECOY not in json.dumps(err.detail)
    mapping = redact_mapping({"headers": {"Cookie": DECOY}, "items": [DECOY], "n": 3})
    assert DECOY not in json.dumps(mapping)
    assert mapping["n"] == 3


def test_decoy_in_log_output_including_args_and_traceback():
    SensitiveValue(DECOY)
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RedactingFilter())
    logger = logging.getLogger("uhi-test-redaction")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.DEBUG)
    logger.info("chamada com %s", DECOY)
    try:
        raise RuntimeError(f"falhou {DECOY}")
    except RuntimeError:
        logger.exception("erro")
    assert DECOY not in stream.getvalue()
    assert MASK in stream.getvalue()


def test_sanitize_url_removes_credentials_query_fragment():
    url = "https://user:pw@example.com:8443/path/a.tif?X-Amz-Signature=abc123&sig=zzz#frag"
    clean = sanitize_url(url)
    assert clean == "https://example.com:8443/path/a.tif"
    assert sanitize_url("http://[::1]:80/x?token=1") == "http://[::1]:80/x"
    assert sanitize_url("http://[bad/x") == "<url-invalida>"


def test_sensitive_url_hides_signature_everywhere():
    raw = "https://data.example.com/a.tif?X-Amz-Signature=sigvalue99&Expires=1"
    url = SensitiveUrl(raw)
    assert "sigvalue99" not in str(url)
    assert "sigvalue99" not in repr(url)
    assert "sigvalue99" not in f"{url}"
    assert url.reveal() == raw
    assert "sigvalue99" not in redact_text(f"falha ao abrir {raw}")
    assert redact_mapping({"url": url})["url"] == "https://data.example.com/a.tif"


def test_redact_text_patterns_without_registered_values():
    text = (
        "Authorization: Bearer abcdef123456\nCookie: sessao=xyz\n"
        "GET /a?access_token=tok123&x=1 password=hunter22 https://u:p4ss@host/p "
        "jwt eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.abcDEF123456"
    )
    out = redact_text(text)
    for leaked in ("abcdef123456", "xyz", "tok123", "hunter22", "p4ss", "eyJhbGciOiJIUzI1"):
        assert leaked not in out
    assert "x=1" in out


def test_short_values_are_not_registered_and_plain_text_unchanged():
    SensitiveValue("ab")
    assert redact_text("tab abc") == "tab abc"
