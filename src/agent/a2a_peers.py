"""A2A client towards remote agents and peer registry (Agent Card).

Used by internal tools and by the CLI for preloading. Peers come from
``Settings.normalized_a2a_peer_configs()`` (env ``A2A_PEER_URLS``: each entry is
``base_url|assistant_id`` of the remote agent).

The registry state lives in an :class:`A2APeerRegistry` instance (created in
``build_agent`` and bound to the graph for introspection from the CLI).
"""

from __future__ import annotations

import json
import time
import uuid
from typing import cast
from urllib.parse import urlsplit

import httpx

from config import Settings, get_logger
from constants.a2a import a2a_jsonrpc_url, well_known_agent_card_url
from constants.agent import GRAPH_ATTR_A2A_REGISTRY
from type_defs.models.a2a.a2a import PeerInfo
from type_defs.models.a2a.a2a_protocol import (
    A2AJsonRpcMessageSendEnvelope,
    A2AOutboundUserMessage,
    A2ATextContentPart,
)
from type_defs.models.common.json_types import JsonDict

logger = get_logger()


class A2APeerRegistry:
    """In-memory registry of A2A peers (one instance per graph construction)."""

    __slots__ = ("_peers",)

    def __init__(self) -> None:
        self._peers: list[PeerInfo] | None = None

    def clear(self) -> None:
        """Mark the registry as not loaded (e.g. tests or explicit reuse)."""
        self._peers = None

    def list_peers(self) -> list[PeerInfo]:
        """Copy of the loaded peers; empty if ``load`` has not been called or after an empty list."""
        if self._peers is None:
            return []
        return list(self._peers)

    async def load(self, settings: Settings) -> list[PeerInfo]:
        """Download the Agent Card of every peer and store the result in this instance."""
        configs = settings.normalized_a2a_peer_configs()
        if not configs:
            self._peers = []
            return []

        peers: list[PeerInfo] = []
        timeout = httpx.Timeout(15.0)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            for idx, (base_url, peer_assistant_id) in enumerate(configs):
                card = await fetch_agent_card(client, base_url, peer_assistant_id)
                name = str(card.get("name", "")).strip() or f"peer_{idx}"
                peers.append(
                    PeerInfo(
                        index=idx,
                        base_url=base_url,
                        assistant_id=peer_assistant_id,
                        name=name,
                        card=card,
                    )
                )

        self._peers = peers
        logger.info("a2a peers cargados: %d", len(peers))
        return peers


def get_a2a_registry_from_graph(graph: object) -> A2APeerRegistry | None:
    """Return the A2A registry that ``build_agent`` bound to the graph, if any."""
    reg = getattr(graph, GRAPH_ATTR_A2A_REGISTRY, None)
    return reg if isinstance(reg, A2APeerRegistry) else None


def bind_a2a_registry_to_graph(graph: object, registry: A2APeerRegistry) -> None:
    """Bind the registry to the graph object (used only in ``build_agent``)."""
    setattr(graph, GRAPH_ATTR_A2A_REGISTRY, registry)


async def fetch_agent_card(client: httpx.AsyncClient, base_url: str, assistant_id: str) -> JsonDict:
    """GET the Agent Card; returns an empty dict on failure."""
    url = well_known_agent_card_url(base_url)
    try:
        resp = await client.get(url, params={"assistant_id": assistant_id})
        resp.raise_for_status()
        data = resp.json()
        return cast(JsonDict, data) if isinstance(data, dict) else {}
    except (httpx.HTTPError, json.JSONDecodeError) as exc:
        logger.warning(
            "a2a Agent Card falló host=%s assistant=%s: %s",
            urlsplit(base_url).hostname,
            assistant_id,
            type(exc).__name__,
        )
        return {}


def _build_message_send_payload(user_text: str, context_id: str | None) -> A2AJsonRpcMessageSendEnvelope:
    """Return the JSON-RPC ``message/send`` envelope for ``user_text`` (with ``contextId`` when given)."""
    text_part: A2ATextContentPart = {"kind": "text", "text": user_text}
    message: A2AOutboundUserMessage = {
        "role": "user",
        "parts": [text_part],
        "messageId": str(uuid.uuid4()),
    }
    if context_id:
        message["contextId"] = context_id
    return {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {"message": message},
    }


def _parse_message_send_result(response: httpx.Response) -> JsonDict:
    """Return the ``result`` object of a ``message/send`` response, or raise when it carries an error."""
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, dict):
        raise RuntimeError("Respuesta A2A no es un objeto JSON")
    envelope = cast(JsonDict, body)
    if "error" in envelope:
        error = envelope["error"]
        detail = error.get("message", str(error)) if isinstance(error, dict) else str(error)
        raise RuntimeError(f"A2A error: {detail}")
    result = envelope.get("result")
    if not isinstance(result, dict):
        raise RuntimeError("A2A sin result en la respuesta")
    return cast(JsonDict, result)


async def a2a_message_send(
    client: httpx.AsyncClient,
    *,
    base_url: str,
    assistant_id: str,
    user_text: str,
    context_id: str | None = None,
) -> JsonDict:
    """POST ``message/send``; returns the ``result`` object or raises."""
    rpc_url = a2a_jsonrpc_url(base_url, assistant_id)
    payload = _build_message_send_payload(user_text, context_id)
    started = time.monotonic()
    response = await client.post(rpc_url, json=payload, headers={"Accept": "application/json"})
    logger.info(
        "a2a message/send saliente: host=%s assistant=%s status=%s duración=%.1fs text_len=%d",
        urlsplit(base_url).hostname,
        assistant_id,
        response.status_code,
        time.monotonic() - started,
        len(user_text),
    )
    return _parse_message_send_result(response)
