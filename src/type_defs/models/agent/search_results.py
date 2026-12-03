"""TypedDicts for the chat service's search results."""

from __future__ import annotations

from typing import TypedDict


class ChatSearchResult(TypedDict):
    """Result of a search in the chat history.

    Returned by ChatService.search_chats and consumed by the memory tools.
    """

    chat_id: str
    preview: str
    ts: str
    role: str
