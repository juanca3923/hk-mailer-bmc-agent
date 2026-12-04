"""Service to manage chats and conversation messages."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from uuid import UUID, uuid4

from sqlalchemy import select, update

from config import get_logger
from constants.agent import SEARCH_PREVIEW_MAX_LEN
from database.engine import get_session
from database.models import Chat, ChatMessage
from type_defs.enums.domain_literals import (
    MESSAGE_TYPE_NORMAL,
    ChatRole,
    MessageType,
)
from type_defs.models.agent.search_results import ChatSearchResult


class ChatService:
    """Manage chats and their messages: creation, persistence and queries."""

    def __init__(self) -> None:
        self.logger = get_logger()

    # ------------------------------------------------------------------
    # Chat management
    # ------------------------------------------------------------------

    async def get_or_create_chat(self, chat_id: UUID | None) -> Chat:
        """Return the existing chat or create a new one if chat_id is None or does not exist.

        Always returns a valid Chat persisted in the DB.
        """
        if chat_id is not None:
            existing = await self._get_chat_by_id(chat_id)
            if existing is not None:
                self.logger.debug("chat recuperado: id=%s", chat_id)
                return existing
            self.logger.info("chat_id=%s no encontrado, se crea uno nuevo", chat_id)

        return await self._create_chat()

    async def _get_chat_by_id(self, chat_id: UUID) -> Chat | None:
        """Find a chat by ID. Returns None when it does not exist."""
        async with get_session() as session:
            chat = await session.get(Chat, chat_id)
        self.logger.debug("_get_chat_by_id: id=%s found=%s", chat_id, chat is not None)
        return chat

    async def _create_chat(self) -> Chat:
        """Create and persist a new chat."""
        async with get_session() as session:
            chat = Chat(id=uuid4())
            session.add(chat)
            await session.commit()
            await session.refresh(chat)
        self.logger.info("chat creado: id=%s", chat.id)
        self.logger.debug("_create_chat: id=%s", chat.id)
        return chat

    async def touch_chat(self, chat_id: UUID) -> None:
        """Update the chat's last_message_at to the current time."""
        now = datetime.now(timezone.utc)
        async with get_session() as session:
            await session.execute(update(Chat).where(Chat.id == chat_id).values(last_message_at=now))
            await session.commit()
        self.logger.debug("touch_chat: id=%s ts=%s", chat_id, now.isoformat())

    # ------------------------------------------------------------------
    # Message management
    # ------------------------------------------------------------------

    async def save_message(
        self,
        *,
        chat_id: UUID,
        role: ChatRole,
        content: str,
        message_type: MessageType = MESSAGE_TYPE_NORMAL,
        agent_run_id: UUID | None = None,
    ) -> ChatMessage:
        """Persist a message in the chat and update last_message_at.

        Parameters
        ----------
        chat_id : UUID
            ID of the chat the message belongs to.
        role : str
            "user" or "assistant".
        content : str
            Message text.
        message_type : str
            "normal", "error" or "cancelled".
        agent_run_id : UUID | None
            ID of the associated run (only for assistant messages).
        """
        async with get_session() as session:
            msg = ChatMessage(
                id=uuid4(),
                chat_id=chat_id,
                role=role,
                message_type=message_type,
                content=content,
                agent_run_id=agent_run_id,
            )
            session.add(msg)
            await session.commit()
            await session.refresh(msg)

        await self.touch_chat(chat_id)
        self.logger.debug(
            "mensaje guardado: chat=%s role=%s type=%s run=%s",
            chat_id,
            role,
            message_type,
            agent_run_id,
        )
        return msg

    async def get_context_messages(
        self,
        chat_id: UUID,
        limit: int = 5,
    ) -> list[ChatMessage]:
        """Return the last `limit` NORMAL messages of the chat as context for the LLM.

        Messages of type 'error' and 'cancelled' are deliberately excluded
        so as not to pollute the model's conversational context.
        Results come in chronological order (oldest first).
        """
        async with get_session() as session:
            result = await session.execute(
                select(ChatMessage)
                .where(
                    ChatMessage.chat_id == chat_id,
                    ChatMessage.message_type == MESSAGE_TYPE_NORMAL,
                )
                .order_by(ChatMessage.ts.desc())
                .limit(limit)
            )
            messages = result.scalars().all()

        # Reorder: oldest to newest to inject in the right order
        ordered = list(reversed(messages))
        self.logger.debug(
            "get_context_messages: chat=%s mensajes=%d limit=%d",
            chat_id,
            len(ordered),
            limit,
        )
        return ordered

    async def get_all_messages(
        self,
        chat_id: UUID,
        limit: int = 100,
    ) -> list[ChatMessage]:
        """Return all the messages of the chat (including error/cancelled) in chronological order.

        Useful for the history visible to the user and for the agent's internal tools.
        """
        async with get_session() as session:
            result = await session.execute(
                select(ChatMessage).where(ChatMessage.chat_id == chat_id).order_by(ChatMessage.ts.asc()).limit(limit)
            )
            messages = list(result.scalars().all())
        self.logger.debug("get_all_messages: chat=%s count=%d limit=%d", chat_id, len(messages), limit)
        return messages

    # ------------------------------------------------------------------
    # Search and listing
    # ------------------------------------------------------------------

    async def search_chats(
        self,
        query: str,
        limit: int = 10,
    ) -> list[ChatSearchResult]:
        """Search chats whose messages contain the given text (ILIKE).

        Return a list of dicts with id, preview of the message that matched and date.

        Note: ILIKE implementation. For larger scale consider migrating to
        PostgreSQL full-text search with tsvector/tsquery.
        """
        pattern = f"%{query}%"
        async with get_session() as session:
            result = await session.execute(
                select(ChatMessage)
                .where(ChatMessage.content.ilike(pattern))
                .order_by(ChatMessage.ts.desc())
                .limit(limit)
            )
            matches = result.scalars().all()

        seen_chats: dict[UUID, ChatSearchResult] = {}
        for msg in matches:
            if msg.chat_id not in seen_chats:
                preview = (
                    msg.content[:SEARCH_PREVIEW_MAX_LEN] + "..."
                    if len(msg.content) > SEARCH_PREVIEW_MAX_LEN
                    else msg.content
                )
                seen_chats[msg.chat_id] = ChatSearchResult(
                    chat_id=str(msg.chat_id),
                    preview=preview,
                    ts=msg.ts.isoformat(),
                    role=msg.role,
                )

        results = list(seen_chats.values())
        self.logger.debug("search_chats: query_len=%d encontrados=%d", len(query), len(results))
        return results

    async def list_recent_chats(self, limit: int = 20) -> list[Chat]:
        """List the most recent chats ordered by last_message_at descending."""
        async with get_session() as session:
            result = await session.execute(select(Chat).order_by(Chat.last_message_at.desc()).limit(limit))
            chats = list(result.scalars().all())
        self.logger.debug("list_recent_chats: total=%d limit=%d", len(chats), limit)
        return chats


@lru_cache(maxsize=1)
def get_chat_service() -> ChatService:
    """Singleton of the ChatService."""
    return ChatService()
