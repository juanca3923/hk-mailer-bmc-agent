"""TypedDicts for the serialized results of MemorySerializer.

They represent the exact structure of the dicts that the memory tools
build to send to the LLM as JSON context.
"""

from __future__ import annotations

from typing import TypedDict


class AgentRunSummary(TypedDict):
    """Serialized summary of an AgentRun for the LLM context."""

    id: str
    chat_id: str | None
    status: str
    user_message: str
    final_reply: str | None
    started_at: str | None
    ended_at: str | None
    total_time_seconds: float | None
    error_text: str | None


class AgentEventSummary(TypedDict):
    """Serialized summary of an AgentEvent for the LLM context."""

    event_type: str
    ts: str
    payload_summary: dict[str, object]


class ChatMessageSummary(TypedDict):
    """Serialized summary of a ChatMessage for the LLM context."""

    role: str
    message_type: str
    content: str
    ts: str
    agent_run_id: str | None
