"""TypedDicts for AgentForge's cross-thread store (AgentPostgresStore)."""

from __future__ import annotations

from typing import TypedDict

from type_defs.models.common.json_types import JsonDict


class MemoryFactEntry(TypedDict):
    """Fact persisted in the store (an entry of agent_memory_facts).

    Used as the return value when inspecting the store from the tools or the API.
    """

    namespace: str
    key: str
    value: JsonDict
    updated_at: str


class MemoryFactSearchResult(TypedDict):
    """Result of an ILIKE search in the cross-thread store."""

    namespace: str
    key: str
    value: JsonDict
