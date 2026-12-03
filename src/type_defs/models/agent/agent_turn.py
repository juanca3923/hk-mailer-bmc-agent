"""Dataclasses que representan el resultado y el contexto de un turno de conversación."""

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
    """Qué pide el llamante en un turno: el mensaje, el chat y de dónde viene.

    Attributes
    ----------
    user_message : str
        Texto enviado por el usuario.
    chat_id : UUID | None
        Chat existente, o ``None`` para crear uno nuevo.
    origin : str
        ``chat`` o ``a2a``; da nombre y tag al trace de Langfuse.
    caller : Mapping[str, str] | None
        Datos del agente que llamó por A2A (``caller_*``); su chat pasa a ser la sesión.
    """

    user_message: str
    chat_id: UUID | None = None
    origin: str = "chat"
    caller: Mapping[str, str] | None = None


@dataclass
class TurnContext:
    """Contexto preparado para la invocación del grafo.

    Agrupa chat_id, run_id y el mensaje nuevo del usuario.
    El historial completo de la conversación lo rehidrata el checkpointer de LangGraph
    a partir de thread_id=chat_id; aquí solo se incluye el HumanMessage del turno actual
    (el mismo texto que envió el usuario).
    """

    chat_id: UUID
    run_id: UUID
    # HumanMessage del turno (texto del usuario sin prefijos)
    messages: list[BaseMessage]
    # Monotonic clock reading at turn start, used only to log the turn duration.
    started_at: float = field(default_factory=time.monotonic)


@dataclass
class AgentTurnResult:
    """Resultado de un turno completo de conversación."""

    reply: str
    chat_id: UUID
    run_id: UUID
    status: TurnStatus
    error_kind: ErrorKind = None
