"""AgentForge types — all the project's typing gathered here.

Subfolders:
- ``type_defs/http/``   : Pydantic models (``BaseModel``) for HTTP contracts.
- ``type_defs/models/`` : ``TypedDict``, dataclasses and Pydantic by domain (``a2a``, ``agent``, ``bmc``...).
- ``type_defs/enums/``  : closed sets of values.
- ``type_defs/ports/``  : ``Protocol`` contracts between layers, by domain.

Import from the concrete module (e.g. ``type_defs.models.common.json_types``) or from
this package when ``from type_defs import ...`` is convenient. The re-exports of
``models`` and ``http`` are defined only in their ``__init__.py`` (without duplicating paths here).
"""

from __future__ import annotations

from type_defs.http import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSummaryResponse,
    EventDetail,
    RunDetailResponse,
    RunTokensSummary,
    StatsResponse,
    StatusAgent,
    StatusResponse,
)
from type_defs.http import __all__ as _http_all
from type_defs.models import (
    EVENT_LLM_END,
    EVENT_LLM_ERROR,
    EVENT_LLM_START,
    EVENT_TOOL_END,
    EVENT_TOOL_ERROR,
    EVENT_TOOL_START,
    MESSAGE_TYPE_CANCELLED,
    MESSAGE_TYPE_ERROR,
    MESSAGE_TYPE_NORMAL,
    ROLE_ASSISTANT,
    ROLE_USER,
    RUN_STATUS_CANCELLED,
    RUN_STATUS_ERROR,
    RUN_STATUS_RUNNING,
    RUN_STATUS_SUCCESS,
    AgentEventSummary,
    AgentEventType,
    AgentRunSummary,
    AgentTurnResult,
    ChatMessageSummary,
    ChatRole,
    ChatSearchResult,
    ChatStreamChunkEvent,
    ChatStreamDoneEvent,
    ChatStreamErrorEvent,
    ChatStreamServerEvent,
    JsonDict,
    LlmEndPayload,
    LlmErrorPayload,
    LlmStartPayload,
    LogFn,
    MemoryFactEntry,
    MemoryFactSearchResult,
    MessageType,
    PeerInfo,
    RunStatus,
    SkillCatalogEntry,
    StreamDoneStatus,
    ToolEndPayload,
    ToolErrorPayload,
    ToolResultLogEntry,
    ToolStartPayload,
    TurnContext,
    TurnStatus,
    chat_stream_event_to_json_line,
)
from type_defs.models import __all__ as _models_all

__all__ = list(_models_all) + list(_http_all)
