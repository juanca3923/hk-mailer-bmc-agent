"""Agent core and CLI.

The console entry point ``main`` lives in ``agent.cli``; it is not re-exported
here to avoid circular imports when ``agent.runtime.runner`` loads.
"""

from __future__ import annotations

from agent.agent import build_agent

__all__ = ["build_agent"]
