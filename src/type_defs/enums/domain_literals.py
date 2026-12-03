"""Shared literals for run statuses, messages and roles (without duplicating unions)."""

from __future__ import annotations

from typing import Final, Literal

# AgentRun.status in the DB and the domain
RunStatus = Literal["running", "success", "cancelled", "error"]

# Result of a turn (AgentTurnResult, ChatResponse.status)
TurnStatus = Literal["success", "cancelled", "error"]

# ChatStreamDoneEvent.status (subset of TurnStatus without "error")
StreamDoneStatus = Literal["success", "cancelled"]

# ChatMessage.message_type
MessageType = Literal["normal", "error", "cancelled"]

# ChatMessage.role
ChatRole = Literal["user", "assistant"]

# Runtime constants (same values as the Literals above).
# ``Final`` keeps the exact literal (e.g. ``Literal['success']``), compatible with ``TurnStatus``.
RUN_STATUS_RUNNING: Final = "running"
RUN_STATUS_SUCCESS: Final = "success"
RUN_STATUS_CANCELLED: Final = "cancelled"
RUN_STATUS_ERROR: Final = "error"

MESSAGE_TYPE_NORMAL: MessageType = "normal"
MESSAGE_TYPE_ERROR: MessageType = "error"
MESSAGE_TYPE_CANCELLED: MessageType = "cancelled"

ROLE_USER: ChatRole = "user"
ROLE_ASSISTANT: ChatRole = "assistant"
