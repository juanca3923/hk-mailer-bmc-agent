"""Callable protocols used in the AI agent."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from type_defs.models.common.json_types import JsonDict


class LogFn(Protocol):
    """Structured logging callable for the agent's execution events.

    Used as the type of the `log_fn` parameter in AgentRunCallbackHandler to
    allow injecting any logging function without coupling to a
    concrete implementation.
    """

    def __call__(
        self,
        *,
        event_type: str,
        agent_run_id: UUID,
        payload: JsonDict,
    ) -> None: ...
