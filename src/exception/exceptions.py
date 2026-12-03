"""Jerarquía de excepciones del agente IA."""

from __future__ import annotations

from langchain_core.tools import ToolException


class AgentError(Exception):
    """Base exception of the AI agent.

    Every domain exception of the agent must inherit from this class to
    allow catching them selectively without trapping system errors.
    """


class AgentConfigError(AgentError):
    """Agent configuration error.

    Raised when configuration files are missing, the prompt is empty,
    or the settings are invalid.
    """


class ToolAgentError(AgentError, ToolException):
    """Error raised from a LangChain tool that must become ``tool_result`` content.

    Subclasses are caught by ``BaseTool`` when ``handle_tool_error`` is enabled
    and are serialized into the ``ToolMessage`` for the LLM (user-facing
    message via ``str(exc)``).
    """
