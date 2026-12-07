"""Formato y validación de IDs de usuario (10 dígitos; 9 en cuentas antiguas)."""
from __future__ import annotations

import re

USER_ID_DIGITS = 10
# Los IDs nuevos tienen 10 dígitos; se aceptan 9 para cuentas creadas antes.
_ID_RE = re.compile(r"^\d{9,10}$")
_CLEAN_RE = re.compile(r"[\s\-.]")


class InvalidUserID(ValueError):
    pass


def normalize_user_id(value: str) -> str:
    """Acepta '123 456 7890', '123-456-7890' o '1234567890' y devuelve los dígitos."""
    digits = _CLEAN_RE.sub("", (value or "").strip())
    if not _ID_RE.match(digits):
        raise InvalidUserID("El ID debe tener 10 dígitos.")
    return digits


def format_user_id(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) in (9, USER_ID_DIGITS):
        return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
    return value


def is_valid_user_id(value: str) -> bool:
    return bool(_ID_RE.match(value or ""))
