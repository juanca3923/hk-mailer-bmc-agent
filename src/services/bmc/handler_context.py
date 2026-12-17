"""Contract of the handler for ticket operations.

It lives here and not in ``type_defs/ports`` because its members are types of the services and configuration
layers (``BmcClient``, ``BmcSettings``); a contract in ``type_defs`` cannot import upwards.
"""

from __future__ import annotations

from typing import Protocol

from commons.bmc.multipart_builder import AttachmentPart
from config.bmc_settings import BmcSettings
from services.bmc.api_client import BmcClient
from type_defs.models.bmc.outputs import BaseOutput


class TicketHandlerContext(Protocol):
    """Minimal handler surface used by incident operations."""

    @property
    def client(self) -> BmcClient:
        """BMC HTTP client."""

    @property
    def settings(self) -> BmcSettings:
        """BMC settings."""

    async def assignee_name(self) -> str:
        """Name the agent takes ownership of a ticket with."""

    def ensure_write_allowed(self) -> BaseOutput | None:
        """Return error output when writes are disabled."""

    def load_attachment(self, file_path: str, display_name: str | None = None) -> AttachmentPart:
        """Load attachment from disk."""
