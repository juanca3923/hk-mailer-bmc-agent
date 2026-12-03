"""TypedDicts for the event payloads persisted in agent_events."""

from __future__ import annotations

from typing import TypedDict

from type_defs.models.common.json_types import JsonDict


class ToolResultLogEntry(TypedDict, total=False):
    """A tool output recorded in llm_start (context prior to the model)."""

    tool_name: str | None
    tool_call_id: str
    content: str | None


class LlmStartPayload(TypedDict, total=False):
    """Payload of the llm_start event. Fields persisted in the DB."""

    model: str | None
    step: int | str
    human_message: str | None
    ai_message: str | None
    tool_results: list[ToolResultLogEntry]


class LlmEndPayload(TypedDict, total=False):
    """Payload of the llm_end event. Fields persisted in the DB."""

    input_tokens: int
    output_tokens: int
    llm_response: str | None


class LlmErrorPayload(TypedDict):
    """Payload of the llm_error event. Fields persisted in the DB."""

    error: str


class ToolStartPayload(TypedDict, total=False):
    """Payload of the tool_start event. Fields persisted in the DB."""

    tool_name: str | None
    input: JsonDict
    tool_call_id: str


class ToolEndPayload(TypedDict):
    """Payload of the tool_end event. Fields persisted in the DB."""

    result: str | JsonDict | None
    duration_seconds: float | None


class ToolErrorPayload(TypedDict, total=False):
    """Payload of the tool_error event. Fields persisted in the DB."""

    error: str
    duration_seconds: float
