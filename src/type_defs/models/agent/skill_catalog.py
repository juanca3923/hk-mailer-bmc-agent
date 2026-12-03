"""TypedDicts for the local skills catalog."""

from __future__ import annotations

from typing import TypedDict


class SkillCatalogEntry(TypedDict):
    """Entry of the skills catalog injected into the system prompt.

    Attributes
    ----------
    stem : str
        Logical name of the skill (file stem or folder name).
    description : str
        Short single-line description for the ``<skills>`` block.
    """

    stem: str
    description: str
