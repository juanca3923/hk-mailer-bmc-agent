"""Pydantic schemas for the ticket lookup endpoint."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from type_defs.enums.bmc import TicketType


class TicketLookupRequest(BaseModel):
    """Request body for ``POST /tickets/lookup``."""

    ticket_number: str = Field(..., max_length=64, description='Incident (INC...) or work order (WO...) number.')
    requester_email: str = Field(..., max_length=254, description='Email of the person who opened the ticket.')

    @field_validator('ticket_number', 'requester_email')
    @classmethod
    def value_is_not_blank(cls, value: str) -> str:
        """Reject blank values and return the trimmed one."""
        trimmed = value.strip()
        if not trimmed:
            msg = 'el valor no puede estar vacío'
            raise ValueError(msg)
        return trimmed


class TicketLookupResponse(BaseModel):
    """Answer of the lookup.

    A ticket that cannot be shown (invalid number, unknown, other requester) is always ``{"found": false}``
    with nothing else set; the endpoint serializes only the fields that were set.
    """

    found: bool
    ticket_number: str | None = None
    ticket_type: TicketType | None = None
    status: str | None = None
    closure_code: str | None = None
    resolution: str | None = None
    customer_email: str | None = None
    public_notes: list[str] | None = None
