"""Shared code (helpers) for the agent's CLI and HTTP service.

The concrete entry points are imported from submodules (e.g. ``http_api.lifecycle``)
to avoid circular imports when ``commons`` loads.
"""

from __future__ import annotations

from commons.text.utils import TextUtils

__all__ = ["TextUtils"]
