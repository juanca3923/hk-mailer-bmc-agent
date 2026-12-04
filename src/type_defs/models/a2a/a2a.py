"""Domain types for the A2A client (remote peers)."""

from __future__ import annotations

from dataclasses import dataclass

from type_defs.models.common.json_types import JsonDict


@dataclass(frozen=True, slots=True)
class PeerInfo:
    """A remote agent discovered through its Agent Card."""

    index: int
    base_url: str
    assistant_id: str
    name: str
    card: JsonDict
