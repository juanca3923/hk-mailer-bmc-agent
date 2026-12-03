"""Helpers for the agent lifecycle in the HTTP service (FastAPI)."""

from __future__ import annotations

import asyncio
from builtins import BaseExceptionGroup
from contextlib import AsyncExitStack

from fastapi import FastAPI

from agent import build_agent
from config import Settings, get_logger
from http_api.state import agent_state

logger = get_logger()


async def start_agent(
    fast_app: FastAPI,
    stack: AsyncExitStack | None = None,
) -> None:
    """Start the agent and leave it in app.state (stack + graph).
    If a stack is passed (from the lifespan) it is used; otherwise one is created (POST /start).
    """
    settings = getattr(fast_app.state, "settings", None) or Settings.load()
    fast_app.state.settings = settings
    if stack is None:
        stack = AsyncExitStack()
        # AsyncExitStack must stay open until stop_agent; async-with would exit too soon.
        await stack.__aenter__()  # noqa: PLC2801  # pylint: disable=unnecessary-dunder-call
    graph = await stack.enter_async_context(build_agent(settings))
    fast_app.state.agent_stack = stack
    fast_app.state.graph = graph
    agent_state.set_allow_concurrent_turns(settings.http_allow_concurrent_turns)
    agent_state.clear_shutdown_requested()
    agent_state.set_status("UP")


def _is_cancel_scope_task_error(exc: BaseException) -> bool:
    """Detect anyio's error when closing in a different task than the one that opened."""
    if isinstance(exc, RuntimeError) and "exit cancel scope" in str(exc).lower():
        return True
    if isinstance(exc, BaseExceptionGroup):
        return any(_is_cancel_scope_task_error(inner) for inner in exc.exceptions)
    return False


async def stop_agent(fast_app: FastAPI) -> None:
    """Stop the agent and free resources (closes the stack). Cancels chats in progress."""
    chat_tasks: set[asyncio.Task[object]] = getattr(fast_app.state, "chat_tasks", set())
    for task in list(chat_tasks):
        task.cancel()
    stack: AsyncExitStack | None = getattr(fast_app.state, "agent_stack", None)
    fast_app.state.agent_stack = None
    fast_app.state.graph = None
    agent_state.set_status("DOWN")
    if stack is not None:
        try:
            await stack.aclose()
        except (RuntimeError, BaseExceptionGroup) as exc:
            if _is_cancel_scope_task_error(exc):
                logger.warning(
                    "Cierre del agente desde otra tarea (MCP/anyio): %s. Agente ya DOWN.",
                    exc,
                )
            else:
                raise
