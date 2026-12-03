"""Reserve/record the DOING_TASK/UP state of a turn (HTTP and inbound A2A).

By default (``HTTP_ALLOW_CONCURRENT_TURNS=1``) ``agent_state`` allows concurrent
turns. With the variable at ``0`` it is one run per turn: a new turn is rejected
while one is in progress. In both cases ``try_begin_task``/``end_task`` keep the
count, so the state only goes back to UP when the last turn in progress ends.
``try_begin_task`` has no ``await`` in between, so it is atomic without needing
an explicit lock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import HTTPException

from http_api.state import agent_state
from type_defs.models.a2a.inbound import A2AInboundRpcFailure


def reserve_turn_or_raise_http() -> None:
    """Reserve the turn; raise HTTP 409 if one is already in progress and concurrent turns are not allowed."""
    if not agent_state.try_begin_task():
        raise HTTPException(
            status_code=409,
            detail={"status": "busy", "message": "ocupado realizando una tarea"},
        )


def restore_agent_up_after_turn() -> None:
    """Record the end of a turn; goes back to UP only if none is left in progress."""
    agent_state.end_task()


@asynccontextmanager
async def http_turn_claim_and_restore_after_task() -> AsyncIterator[None]:
    """Reserve a turn for POST /chat: restores the state on leaving the block (after the turn's await)."""
    reserve_turn_or_raise_http()
    try:
        yield
    finally:
        restore_agent_up_after_turn()


@asynccontextmanager
async def http_turn_claim_for_stream() -> AsyncIterator[None]:
    """Reserve a turn for POST /chat/stream; the restoration is done by ``stream_sse``."""
    reserve_turn_or_raise_http()
    yield


def a2a_reserve_turn_or_busy(failure_busy: A2AInboundRpcFailure) -> A2AInboundRpcFailure | None:
    """Si hay hueco, reserva el turno y retorna None; si está ocupado, retorna ``failure_busy``."""
    if not agent_state.try_begin_task():
        return failure_busy
    return None
