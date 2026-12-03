"""AgentForge HTTP service.

The FastAPI application and the Uvicorn entry point are in ``http_api.app``.
This ``__init__`` is empty on purpose: importing ``app`` here when the package
loaded caused a cycle with ``commons`` (``http_api.lifecycle`` imports
``http_api.state`` while ``commons`` is still initializing).

Always use ``from http_api.app import app`` or the object path ``http_api.app:app``.
"""

from __future__ import annotations

__all__: list[str] = []
