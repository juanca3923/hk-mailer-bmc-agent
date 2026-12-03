"""Persistence of trace events per run (LLM/tools callbacks)."""

from __future__ import annotations

from functools import lru_cache
from uuid import UUID

from config import get_logger
from database.engine import get_session
from database.models import AgentEvent
from exception import AgentError
from type_defs.enums.event_types import AgentEventType
from type_defs.models.common.json_types import JsonDict


class AgentEventsService:
    """Insert rows into ``agent_events`` without interrupting the agent if the DB fails."""

    def __init__(self) -> None:
        self.logger = get_logger()

    async def insert_event(
        self,
        *,
        agent_run_id: UUID,
        event_type: AgentEventType,
        payload: JsonDict,
    ) -> None:
        """Insert a trace event; persistence failures are only logged."""
        try:
            async with get_session() as session:
                session.add(
                    AgentEvent(
                        agent_run_id=agent_run_id,
                        event_type=event_type,
                        payload=payload,
                    )
                )
                await session.commit()
        except AgentError as error:
            self.logger.error(
                "Error al insertar evento %s (run=%s): %s", event_type, agent_run_id, type(error).__name__
            )


@lru_cache(maxsize=1)
def get_agent_events_service() -> AgentEventsService:
    """Singleton of the agent events service."""
    return AgentEventsService()
