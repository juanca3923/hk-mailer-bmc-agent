"""Chat streaming events (SSE) — wire types server → client."""

from __future__ import annotations

import json
from typing import Literal, TypedDict, cast

from type_defs.enums.domain_literals import StreamDoneStatus


class ChatStreamChunkEvent(TypedDict):
    """Fragmento de texto del modelo (delta)."""

    type: Literal["chunk"]
    text: str


class ChatStreamDoneEvent(TypedDict):
    """End of turn with metadata aligned with the HTTP response of /chat."""

    type: Literal["done"]
    chat_id: str
    run_id: str
    status: StreamDoneStatus
    reply: str


class ChatStreamErrorEvent(TypedDict):
    """Error controlado tras persistencia del turno (detalle visible)."""

    type: Literal["error"]
    detail: str


ChatStreamServerEvent = ChatStreamChunkEvent | ChatStreamDoneEvent | ChatStreamErrorEvent


def chat_stream_event_to_json_line(event: ChatStreamServerEvent) -> str:
    """Serialize an event to a JSON line (without the ``data:`` prefix or CRLF)."""
    payload: dict[str, object] = cast(dict[str, object], event)
    return json.dumps(payload, ensure_ascii=False)
