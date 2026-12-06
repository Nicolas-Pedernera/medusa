"""Formato y validación de IDs de usuario (9 dígitos)."""
from __future__ import annotations

import re

USER_ID_DIGITS = 9
_ID_RE = re.compile(r"^\d{9}$")
_CLEAN_RE = re.compile(r"[\s\-.]")


class InvalidUserID(ValueError):
    pass


def normalize_user_id(value: str) -> str:
    """Acepta '123 456 789', '123-456-789' o '123456789' y devuelve los 9 dígitos."""
    digits = _CLEAN_RE.sub("", (value or "").strip())
    if not _ID_RE.match(digits):
        raise InvalidUserID("El ID debe tener exactamente 9 dígitos.")
    return digits


def format_user_id(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == USER_ID_DIGITS:
        return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
    return value


def is_valid_user_id(value: str) -> bool:
    return bool(_ID_RE.match(value or ""))
