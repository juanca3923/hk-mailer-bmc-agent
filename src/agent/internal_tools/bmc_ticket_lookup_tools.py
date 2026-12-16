"""LangChain tool that reads the state of a ticket for its requester: status, closure and public notes.

Shares the lazy ``BaseToolHandler`` singleton via ``services.bmc.tool_handler.get_shared_handler()``, like the
other ``bmc_*_tools`` modules. The filtering (requester check, public notes only, masked personal data) happens in
``services.bmc.ticket_lookup`` before anything reaches the model.
"""

from __future__ import annotations

import json
import logging
from typing import Annotated

from langchain_core.tools import BaseTool
from pydantic import Field

from agent.internal_tools.base import ToolSet
from commons.text.masking import mask_email, mask_ticket_number
from exception.mcp import MCPClientError
from services.bmc import tool_handler
from services.bmc.ticket_lookup import lookup_ticket
from services.bmc.tool_handler import BaseToolHandler

logger = logging.getLogger(__name__)


class TicketLookupTools(ToolSet):
    """Tool that tells a requester the state of their own ticket."""

    async def lookup_ticket(
        self,
        ticket_number: Annotated[
            str,
            Field(min_length=1, description='Incident Number (INC...) or Work Order ID (WO...) to look up.'),
        ],
        requester_email: Annotated[
            str,
            Field(min_length=1, description="Email of the person asking, exactly as in the request's Correo: line."),
        ],
    ) -> str:
        """Look up a ticket's state for the person who opened it.

        Returns
        -------
        str
            JSON: ``{"found": false}`` when the ticket cannot be shown, otherwise ``found``, ``ticket_number``,
            ``ticket_type``, ``status``, ``abierto``, ``closure_code``, ``resolution``, ``customer_email`` and
            ``public_notes``; on a BMC failure, ``success`` false and the error message.
        """
        handler = tool_handler.get_shared_handler()
        try:
            result = await lookup_ticket(handler.client, handler.settings, ticket_number, requester_email)
        except MCPClientError as exc:
            logger.warning('bmc_lookup_ticket failed: status_code=%s', exc.status_code)
            return BaseToolHandler.failure(exc).model_dump_json()
        logger.info(
            'bmc_lookup_ticket found=%s ticket=%s requester=%s',
            result is not None,
            mask_ticket_number(ticket_number),
            mask_email(requester_email),
        )
        if result is None:
            return json.dumps({'found': False})
        payload = {
            'found': True,
            'ticket_number': result.ticket_number,
            'ticket_type': result.ticket_type.value,
            'status': result.status,
            'abierto': result.abierto,
            'closure_code': result.closure.code,
            'resolution': result.closure.resolution,
            'customer_email': result.customer_email,
            'public_notes': list(result.public_notes),
        }
        return json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def get_tools() -> list[BaseTool]:
        """Return the tools of this group, ready to register on the agent."""
        tools = TicketLookupTools()
        return [
            tools.build(
                tools.lookup_ticket,
                name='bmc_lookup_ticket',
                description=(
                    'Read the state of an existing Incident or Work Order for the person who opened it: status '
                    '(in Spanish), whether it is still open, closure code and resolution when it is resolved or '
                    'closed, and the latest public notes of the help desk. Use it only when the request asks to '
                    'consult a ticket (Acción: consultar); never to browse tickets. The ticket is shown only when '
                    'the email matches its requester: any other case (invalid number, unknown ticket, another '
                    'requester) answers exactly {"found": false}. Read-only. Names of people, emails and phone '
                    'numbers are already masked in the notes and the resolution.'
                ),
            ),
        ]
