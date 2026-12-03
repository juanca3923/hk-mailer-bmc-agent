"""Extraction of the final user-visible reply from LangGraph messages."""

from __future__ import annotations

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from agent.observability.interceptor_helpers import InterceptorHelpers
from config import get_logger

logger = get_logger()


class ReplyExtractor:
    """Extract the agent's last user-visible reply from a list of messages."""

    def from_messages(self, messages: list[BaseMessage]) -> str:
        """Return the final visible text from the graph's message output.

        Order of preference:
          1. Last AIMessage with non-empty content and no tool_calls (post-tools reply).
          2. Last AIMessage with any non-empty content.
          3. Last ToolMessage with non-empty textual content.
          4. Fallback when no condition applies.
        """
        result = self.try_ai_no_tools(messages) or self.try_ai_any(messages) or self._try_tool_message(messages)
        if result:
            logger.debug("reply_extractor: respuesta extraída len=%d", len(result))
            return result
        logger.debug("reply_extractor: sin respuesta en %d mensajes, usando fallback", len(messages))
        return "(Sin respuesta del agente)"

    @staticmethod
    def ai_message_text(msg: AIMessage) -> str:
        """Texto visible del usuario a partir de ``content`` (str o bloques multimodal)."""
        return InterceptorHelpers.llm_message_body_text(msg.content)

    @staticmethod
    def try_ai_no_tools(messages: list[BaseMessage]) -> str | None:
        """Última AIMessage con contenido y sin tool_calls."""
        for msg in reversed(messages):
            if not isinstance(msg, AIMessage):
                continue
            text = ReplyExtractor.ai_message_text(msg)
            if not text or getattr(msg, "tool_calls", None):
                continue
            return text
        return None

    @staticmethod
    def try_ai_any(messages: list[BaseMessage]) -> str | None:
        """Última AIMessage con cualquier contenido no vacío."""
        for msg in reversed(messages):
            if not isinstance(msg, AIMessage):
                continue
            text = ReplyExtractor.ai_message_text(msg)
            if text:
                return text
        return None

    def _try_tool_message(self, messages: list[BaseMessage]) -> str | None:
        """Último ToolMessage con contenido textual (cuando el modelo devolvió content vacío)."""
        for msg in reversed(messages):
            if not isinstance(msg, ToolMessage) or not msg.content:
                continue
            text = self.tool_message_text(msg)
            if text and text.strip():
                return text
        return None

    @staticmethod
    def tool_message_text(msg: ToolMessage) -> str:
        """Normalize the content of a ToolMessage to a string."""
        if isinstance(msg.content, str):
            return msg.content
        if isinstance(msg.content, list):
            parts = [
                content.get("text", content) if isinstance(content, dict) else str(content) for content in msg.content
            ]
            return " ".join(str(part) for part in parts if part)
        return str(msg.content)
