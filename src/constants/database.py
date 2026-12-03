"""Database constants: column lengths, separators and fixed SQL."""

from __future__ import annotations

SHORT_STRING_DB_LEN = 20


EVENT_TYPE_DB_LEN = 40


# Separator used to serialize a namespace tuple[str, ...] into a VARCHAR column.
# Unit Separator (ASCII 31), improbable en datos normales
NS_SEP = "\x1f"


DELETE_CASCADE_SQL = "all, delete-orphan"
