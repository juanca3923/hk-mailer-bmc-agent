"""Constants of the A2A protocol (inbound JSON-RPC and relative HTTP paths)."""

from __future__ import annotations

# JSON-RPC 2.0 — standard error codes and the project's convention for "busy"
JSONRPC_PARSE_ERROR = -32700
JSONRPC_INVALID_REQUEST = -32600
JSONRPC_METHOD_NOT_FOUND = -32601
JSONRPC_INVALID_PARAMS = -32602
JSONRPC_INTERNAL_ERROR = -32603
JSONRPC_SERVER_BUSY = -32000

# Calling agent's metadata in ``message.metadata`` (joins the Langfuse traces of both agents)
CALLER_METADATA_KEYS = ('caller_agent', 'caller_chat_id', 'caller_run_id')
CALLER_METADATA_MAX_CHARS = 64

# User-visible error messages (Spanish)
MSG_PARSE_ERROR = "Parse error"
MSG_INVALID_REQUEST = "Invalid Request"
MSG_PARAMS_OBJECT = "params debe ser un objeto"
MSG_PARAMS_MESSAGE = "params.message es obligatorio"
MSG_PARTS_EMPTY = "parts no puede estar vacío"
MSG_NO_TEXT_IN_PARTS = "No hay texto en parts"
MSG_CONTEXT_ID_STRING = "contextId debe ser string"
MSG_CONTEXT_ID_UUID = "contextId debe ser un UUID"
MSG_AGENT_UNAVAILABLE = "Agente no disponible"
MSG_SHUTDOWN = "Servicio en proceso de parada"
MSG_AGENT_BUSY = "Agente ocupado"

WELL_KNOWN_AGENT_CARD_PATH = "/.well-known/agent-card.json"


def well_known_agent_card_url(base_url: str) -> str:
    """Absolute URL for GET Agent Card (without the ``assistant_id`` query)."""
    return f"{base_url.rstrip('/')}{WELL_KNOWN_AGENT_CARD_PATH}"


def a2a_jsonrpc_url(base_url: str, assistant_id: str) -> str:
    """URL absoluta del endpoint JSON-RPC ``POST /a2a/{assistant_id}``."""
    return f"{base_url.rstrip('/')}/a2a/{assistant_id}"
