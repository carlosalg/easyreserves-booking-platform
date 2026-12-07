import re
from contextvars import ContextVar, Token
from uuid import uuid4

CORRELATION_HEADER = "X-Correlation-ID"
_CORRELATION_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def new_correlation_id() -> str:
    return uuid4().hex


def resolve_correlation_id(value: str | None) -> str:
    """Acepta un ID externo solo si cumple el formato; si no, genera uno."""

    if value is not None:
        candidate = value.strip()
        if _CORRELATION_PATTERN.fullmatch(candidate):
            return candidate
    return new_correlation_id()


def get_correlation_id() -> str:
    return _correlation_id.get()


def set_correlation_id(value: str) -> Token[str]:
    return _correlation_id.set(value)


def reset_correlation_id(token: Token[str]) -> None:
    _correlation_id.reset(token)
