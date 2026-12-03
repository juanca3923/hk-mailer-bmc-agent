"""Pure parsing of a staging ``manifest.json``."""

from __future__ import annotations

import json

from commons.bmc.discarded_files import parse_discarded
from type_defs.models.bmc.staged_outcome import StagedManifest


def _entry(item: object) -> tuple[str, str] | None:
    """Return ``(name, description)`` of one manifest item, or ``None`` when it has no usable name."""
    if not isinstance(item, dict):
        return None
    name = item.get('name')
    if not isinstance(name, str) or not name:
        return None
    description = item.get('description')
    text = description.strip() if isinstance(description, str) else ''
    return name, text or name


def _entries(files: list[object]) -> list[tuple[str, str]] | None:
    """Return every item as ``(name, description)``, or ``None`` as soon as one has no usable name."""
    entries: list[tuple[str, str]] = []
    for item in files:
        entry = _entry(item)
        if entry is None:
            return None
        entries.append(entry)
    return entries


def parse_manifest(text: str) -> StagedManifest | None:
    """Parse the manifest text into the files to upload and the ones the sender discarded.

    Parameters
    ----------
    text : str
        Content of ``manifest.json``.

    Returns
    -------
    StagedManifest | None
        ``None`` when it is not JSON, has no ``files`` list or any file has no name; the ``discarded`` list
        is optional and never makes the manifest invalid.
    """
    try:
        data = json.loads(text)
    except ValueError:
        return None
    files = data.get('files') if isinstance(data, dict) else None
    entries = _entries(files) if isinstance(files, list) else None
    if entries is None:
        return None
    return StagedManifest(entries, parse_discarded(data.get('discarded')))
