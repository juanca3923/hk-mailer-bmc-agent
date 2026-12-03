"""Utilidades generales del proyecto."""

from __future__ import annotations

from uuid import UUID


def parse_uuid_param(value: str, label: str) -> UUID | str:
    """Parse a UUID string; return an error message string if invalid."""
    try:
        return UUID(value)
    except ValueError:
        return f"{label} inválido: '{value}'"


class TextUtils:
    """Reusable text manipulation utilities for the whole application."""

    @staticmethod
    def truncate(text: str, limit_chars: int) -> str:
        """Truncate a text to a maximum number of characters, adding a truncation marker."""
        if len(text) <= limit_chars:
            return text
        return text[:limit_chars] + f"...(truncated {len(text) - limit_chars} chars)"
