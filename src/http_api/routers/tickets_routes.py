"""Ticket lookup: lets another service ask the state of a ticket by its number and requester email."""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends, HTTPException, status

from commons.text.masking import mask_email, mask_ticket_number
from config import get_logger
from constants.bmc.tickets import LOOKUP_MIN_SECONDS
from exception.mcp import MCPClientError
from http_api.routers.people_routes import require_verify_key
from services.bmc import tool_handler
from services.bmc.ticket_lookup import lookup_ticket
from type_defs.http.tickets import TicketLookupRequest, TicketLookupResponse

logger = get_logger()

router = APIRouter(prefix='/tickets', tags=['tickets'])


async def _wait_for_minimum_time(started_at: float) -> None:
    """Sleep until the answer has taken ``LOOKUP_MIN_SECONDS``, so timing does not tell found from not found."""
    remaining = LOOKUP_MIN_SECONDS - (time.monotonic() - started_at)
    if remaining > 0:
        await asyncio.sleep(remaining)


@router.post(
    '/lookup',
    response_model=TicketLookupResponse,
    response_model_exclude_unset=True,
    dependencies=[Depends(require_verify_key)],
)
async def lookup(body: TicketLookupRequest) -> TicketLookupResponse:
    """Return status, closure and public notes of a ticket, only when the email matches its requester."""
    started_at = time.monotonic()
    handler = tool_handler.get_shared_handler()
    try:
        result = await lookup_ticket(handler.client, handler.settings, body.ticket_number, body.requester_email)
    except MCPClientError as exc:
        logger.error('tickets/lookup: BMC lookup failed status=%s', exc.status_code)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail='No se pudo consultar BMC') from exc
    logger.info(
        'tickets/lookup: found=%s ticket=%s requester=%s',
        result is not None,
        mask_ticket_number(body.ticket_number),
        mask_email(body.requester_email),
    )
    await _wait_for_minimum_time(started_at)
    if result is None:
        return TicketLookupResponse(found=False)
    return TicketLookupResponse(
        found=True,
        ticket_number=result.ticket_number,
        ticket_type=result.ticket_type,
        status=result.status,
        closure_code=result.closure_code,
        resolution=result.resolution,
        customer_email=result.customer_email,
        public_notes=list(result.public_notes),
    )
