"""Helpers of the HTTP chat endpoint."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException

from agent.runtime.runner import get_agent_runner
from config import get_logger
from http_api.agent_turn_guard import (
    http_turn_claim_and_restore_after_task,
    restore_agent_up_after_turn,
)
from http_api.state import agent_state
from services.persistence.agent_events_service import get_agent_events_service
from type_defs import ChatRequest, ChatResponse, chat_stream_event_to_json_line
from type_defs.models.agent.agent_turn import TurnRequest

logger = get_logger()


class ChatHandler:
    """Group the internal helpers of the POST /chat endpoint."""

    @staticmethod
    async def run_registered_turn(fast_app: FastAPI, body: ChatRequest, graph: object) -> ChatResponse:
        """POST /chat: reserve the turn, run it in a registered task and restore the state when done."""
        async with http_turn_claim_and_restore_after_task():
            chat_tasks: set[asyncio.Task[object]] = getattr(fast_app.state, "chat_tasks", set())
            task: asyncio.Task[ChatResponse] = asyncio.create_task(ChatHandler.execute(body, graph))
            chat_tasks.add(task)
            try:
                return await task
            finally:
                chat_tasks.discard(task)

    @staticmethod
    def get_graph_or_raise(fast_app: FastAPI) -> object:
        """Return the agent graph or raise HTTPException 503 when it is not available."""
        graph = getattr(fast_app.state, "graph", None)
        if graph is None:
            raise HTTPException(status_code=503, detail="Agente no disponible")
        return graph

    @staticmethod
    def check_shutdown_or_raise() -> None:
        """Raise HTTPException 503 if the agent is shutting down."""
        if agent_state.shutdown_requested:
            raise HTTPException(status_code=503, detail="Servicio en proceso de parada")

    @staticmethod
    async def execute(
        body: ChatRequest,
        graph: object,
    ) -> ChatResponse:
        """Run the chat turn inside the cancellable task."""
        logger.info("chat: iniciando turno mensaje_len=%d", len(body.message))
        runner = get_agent_runner()
        result = await runner.run_agent_turn(
            TurnRequest(user_message=body.message, chat_id=body.chat_id),
            graph,
            events_service=get_agent_events_service(),
        )
        logger.info(
            "chat: turno completado run=%s chat=%s status=%s",
            result.run_id,
            result.chat_id,
            result.status,
        )
        return ChatResponse(
            reply=result.reply,
            chat_id=result.chat_id,
            run_id=result.run_id,
            status=result.status,
        )

    @staticmethod
    async def stream_sse(
        body: ChatRequest,
        graph: object,
    ) -> AsyncIterator[bytes]:
        """Iterate the turn's streaming events and emit them as SSE lines (UTF-8)."""
        runner = get_agent_runner()
        events_svc = get_agent_events_service()
        try:
            async for event in runner.stream_agent_turn(
                TurnRequest(user_message=body.message, chat_id=body.chat_id),
                graph,
                events_service=events_svc,
            ):
                line = "data: " + chat_stream_event_to_json_line(event) + "\n\n"
                yield line.encode("utf-8")
        finally:
            restore_agent_up_after_turn()
