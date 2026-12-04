"""Models of the inbound A2A JSON-RPC (``message/send``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from type_defs.models.a2a.a2a_protocol import JsonRpcErrorEnvelope, JsonRpcId


@dataclass(frozen=True, slots=True)
class A2AInboundRpcFailure:
    """Error response ready to serialize as JSON + HTTP status code."""

    envelope: JsonRpcErrorEnvelope
    http_status: int


@dataclass(frozen=True, slots=True)
class A2AInboundMessageSendRequest:
    """Validated input to run a ``message/send`` turn."""

    req_id: JsonRpcId
    user_text: str
    chat_id: UUID | None
    caller: dict[str, str] = field(default_factory=dict)
