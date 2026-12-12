"""Redacao de segredos (BR4.3, NFR3.1, NFR3.3).

Nenhuma credencial, token, cabecalho de autorizacao ou URL assinada pode aparecer em log,
excecao, resumo, metadado ou procedencia. Este modulo nao depende de nenhum outro modulo do
pacote, para poder ser importado por todos.
"""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qsl, urlsplit

MASK = "***"
MIN_SECRET_LENGTH = 4

SENSITIVE_HEADERS = frozenset(
    {"authorization", "proxy-authorization", "cookie", "set-cookie", "x-api-key"}
)
SENSITIVE_KEY_PARTS = (
    "token",
    "password",
    "passwd",
    "secret",
    "credential",
    "signature",
    "api_key",
    "apikey",
    "access_key",
    "authorization",
    "cookie",
)
SENSITIVE_QUERY_KEYS = frozenset(
    {
        "x-amz-signature",
        "x-amz-credential",
        "x-amz-security-token",
        "signature",
        "sig",
        "token",
        "access_token",
        "id_token",
        "refresh_token",
        "key",
        "api_key",
        "apikey",
        "password",
        "se",
        "sp",
        "sv",
    }
)

_lock = threading.Lock()
_known_secrets: set[str] = set()


def register_secret(value: str) -> None:
    """Registra um valor conhecido para mascaramento em todo texto livre."""
    if len(value) >= MIN_SECRET_LENGTH:
        with _lock:
            _known_secrets.add(value)


def clear_registered_secrets() -> None:
    """Esvazia o registro (usado em testes e no fim de uma execucao)."""
    with _lock:
        _known_secrets.clear()


class SensitiveValue:
    """Valor secreto: repr, str e format devolvem `***`; so `reveal()` entrega o conteudo."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value
        register_secret(value)

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return MASK

    def __str__(self) -> str:
        return MASK

    def __format__(self, format_spec: str) -> str:
        return MASK

    def __bool__(self) -> bool:
        return bool(self._value)

    def __reduce__(self) -> Any:
        raise TypeError("SensitiveValue nao pode ser serializado")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, SensitiveValue) and self._value == other._value

    def __hash__(self) -> int:
        return hash(self._value)


class SensitiveUrl:
    """URL que pode carregar assinatura: o bruto fica em memoria; a forma externa e sanitizada."""

    __slots__ = ("_raw",)

    def __init__(self, raw: str) -> None:
        self._raw = raw
        for key, value in _query_pairs(raw):
            if key.lower() in SENSITIVE_QUERY_KEYS:
                register_secret(value)

    def reveal(self) -> str:
        return self._raw

    def __str__(self) -> str:
        return sanitize_url(self._raw)

    def __repr__(self) -> str:
        return f"SensitiveUrl({sanitize_url(self._raw)!r})"

    def __format__(self, format_spec: str) -> str:
        return format(str(self), format_spec)

    def __reduce__(self) -> Any:
        raise TypeError("SensitiveUrl nao pode ser serializado")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, SensitiveUrl) and self._raw == other._raw

    def __hash__(self) -> int:
        return hash(self._raw)


def _query_pairs(url: str) -> list[tuple[str, str]]:
    try:
        return parse_qsl(urlsplit(url).query, keep_blank_values=True)
    except ValueError:
        return []


def sanitize_url(url: str) -> str:
    """Mantem esquema, host (sem credenciais) e caminho; remove query e fragmento."""
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        port = f":{parts.port}" if parts.port else ""
    except ValueError:
        return "<url-invalida>"
    if ":" in host:
        host = f"[{host}]"
    if not parts.scheme and not host:
        return urlsplit(url)._replace(query="", fragment="").geturl()
    return f"{parts.scheme}://{host}{port}{parts.path}"


_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?i)\b(authorization|proxy-authorization)\b(\"?\s*[:=]\s*\"?)"
            r"(?:(?:bearer|basic|token)\s+)?[^\s\"',;&]+"
        ),
        r"\1\2" + MASK,
    ),
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9\-._~+/]{6,}=*"), r"\1 " + MASK),
    (
        re.compile(r"(?i)\b(set-cookie|cookie|x-api-key)\b(\"?\s*[:=]\s*\"?)[^\r\n\"']+"),
        r"\1\2" + MASK,
    ),
    (
        re.compile(
            r"(?i)([?&;\s\"'](?:x-amz-[a-z-]+|signature|sig|token|access_token|id_token|"
            r"refresh_token|api_key|apikey|key|password|passwd|secret)=)[^&\s\"']+"
        ),
        r"\1" + MASK,
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|api_key|apikey|access_token)\b"
            r"(\"?\s*[:=]\s*\"?)[^\s\"',;&]+"
        ),
        r"\1\2" + MASK,
    ),
    (re.compile(r"(?i)(://)[^/\s:@]+:[^/\s@]+@"), r"\1" + MASK + "@"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"), MASK),
)


def redact_text(text: str) -> str:
    """Mascara valores conhecidos e padroes de token, cabecalho e parametros assinados."""
    result = str(text)
    with _lock:
        secrets = sorted(_known_secrets, key=len, reverse=True)
    for secret in secrets:
        if secret in result:
            result = result.replace(secret, MASK)
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def is_sensitive_key(key: str) -> bool:
    """Indica se o nome de uma chave (cabecalho, campo de config) carrega segredo."""
    lowered = key.lower()
    return lowered in SENSITIVE_HEADERS or any(part in lowered for part in SENSITIVE_KEY_PARTS)


def _redact_value(value: object) -> object:
    if isinstance(value, SensitiveValue):
        return MASK
    if isinstance(value, SensitiveUrl):
        return sanitize_url(value.reveal())
    if isinstance(value, Mapping):
        return redact_mapping(value)
    if isinstance(value, list | tuple | set | frozenset):
        return [_redact_value(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def redact_mapping(values: Mapping[str, object]) -> dict[str, object]:
    """Mascara cabecalhos e chaves sensiveis e passa os textos por `redact_text`."""
    result: dict[str, object] = {}
    for key, value in values.items():
        name = str(key)
        result[name] = MASK if is_sensitive_key(name) else _redact_value(value)
    return result


class RedactingFilter(logging.Filter):
    """Filtro de `logging` que aplica `redact_text` a cada registro (NFR3.3, NFR3.7)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_text(record.getMessage())
        record.args = None
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = redact_text(record.exc_text)
        if record.stack_info:
            record.stack_info = redact_text(record.stack_info)
        return True
