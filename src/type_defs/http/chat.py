"""Pydantic schemas for the chat endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from type_defs.enums.domain_literals import TurnStatus


class ChatRequest(BaseModel):
    """Cuerpo de la petición POST /chat."""

    message: str
    # ID of the existing chat to continue a conversation; None creates a new one
    chat_id: UUID | None = None


class ChatResponse(BaseModel):
    """Respuesta de POST /chat."""

    reply: str
    chat_id: UUID
    run_id: UUID
    status: TurnStatus


class ChatMessageResponse(BaseModel):
    """A chat message serialized for the API."""

    id: UUID
    role: str
    message_type: str
    content: str
    ts: datetime
    agent_run_id: UUID | None


class ChatSummaryResponse(BaseModel):
    """Summary of a chat for the GET /chats listing."""

    id: UUID
    created_at: datetime
    last_message_at: datetime
