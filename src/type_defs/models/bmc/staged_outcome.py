"""Resultado acumulado de subir los archivos de una carpeta compartida."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple


@dataclass
class StagedOutcome:
    """Accumulated result of one staging folder."""

    attached: list[str] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    failed: list[dict[str, str]] = field(default_factory=list)
    sizes: dict[str, int] = field(default_factory=dict)


class StagedFile(NamedTuple):
    """One file of a staging folder that will be uploaded to the ticket."""

    name: str
    shown_name: str
    description: str


class StagedManifest(NamedTuple):
    """What the shared folder's manifest says: the files to upload and the ones the sender left out."""

    entries: list[tuple[str, str]]
    discarded: list[tuple[str, str]]
