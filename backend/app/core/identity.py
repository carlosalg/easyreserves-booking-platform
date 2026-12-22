"""Normalización y claves de unicidad de identidad.

Las claves de unicidad se guardan en la misma tabla de persistencia que los
usuarios. No dependen de índices secundarios: la clave primaria (email o
subject) es la autoridad.
"""

from __future__ import annotations

import re

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_EMAIL_MAX_LENGTH = 254


def normalize_email(value: str | None) -> str:
    """Devuelve el correo canónico usado por SQLite y DynamoDB."""

    if not isinstance(value, str):
        return ""
    return value.strip().lower()


def is_valid_email(value: str | None) -> bool:
    normalized = normalize_email(value)
    return (
        bool(normalized)
        and len(normalized) <= _EMAIL_MAX_LENGTH
        and bool(_EMAIL_PATTERN.fullmatch(normalized))
    )


def email_lock_key(email: str | None) -> str:
    return f"EMAIL#{normalize_email(email)}"


def auth_subject_lock_key(subject: str) -> str:
    """El subject es opaco: no se recorta ni se transforma."""

    return f"AUTH#{subject}"
