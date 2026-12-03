"""Dataclasses that represent the result and the context of a conversation turn."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from langchain_core.messages import BaseMessage

from type_defs.enums.domain_literals import TurnStatus

ErrorKind = Literal["llm_provider", "functional"] | None


@dataclass(frozen=True)
class TurnRequest:
    """What the caller asks for in a turn: the message, the chat and where it comes from.

    Attributes
    ----------
    user_message : str
        Text sent by the user.
    chat_id : UUID | None
        Existing chat, or ``None`` to create a new one.
    origin : str
        ``chat`` or ``a2a``; gives name and tag to the Langfuse trace.
    caller : Mapping[str, str] | None
        Data of the agent that called through A2A (``caller_*``); its chat becomes the session.
    """

    user_message: str
    chat_id: UUID | None = None
    origin: str = "chat"
    caller: Mapping[str, str] | None = None


@dataclass
class TurnContext:
    """Context prepared for the graph invocation.

    Groups chat_id, run_id and the user's new message.
    The complete conversation history is rehydrated by the LangGraph checkpointer
    from thread_id=chat_id; only the current turn's HumanMessage is included here
    (the same text the user sent).
    """

    chat_id: UUID
    run_id: UUID
    # The turn's HumanMessage (user text without prefixes)
    messages: list[BaseMessage]
    # Monotonic clock reading at turn start, used only to log the turn duration.
    started_at: float = field(default_factory=time.monotonic)


@dataclass
class AgentTurnResult:
    """Result of a complete conversation turn."""

    reply: str
    chat_id: UUID
    run_id: UUID
    status: TurnStatus
    error_kind: ErrorKind = None
