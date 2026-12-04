"""Result of looking a ticket up for another service: status, closure and public notes, no people."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from type_defs.enums.bmc import TicketType


@dataclass(frozen=True)
class TicketLookupResult:
    """What the lookup may reveal about a ticket (never a person's name or the internal assignment).

    Attributes
    ----------
    ticket_number : str
        Normalized ticket number (upper case).
    ticket_type : TicketType
        Incident or work order.
    status : str
        BMC ``Status`` as is (English).
    closure_code : str | None
        BMC status reason, only when the ticket is resolved or closed.
    resolution : str | None
        Resolution text, only when the ticket is resolved or closed; masked and cut.
    customer_email : str
        Requester email as stored in BMC.
    public_notes : tuple[str, ...]
        Latest public notes, chronological, one line each, masked and cut.
    """

    ticket_number: str
    ticket_type: TicketType
    status: str
    closure_code: str | None
    resolution: str | None
    customer_email: str
    public_notes: tuple[str, ...]


class TicketLookupFields(NamedTuple):
    """Where each piece of the lookup lives in the BMC form of one ticket kind.

    Attributes
    ----------
    email : str
        Requester email field.
    status_reason : str
        Closure code field.
    resolution : str
        Resolution text field.
    person_names : tuple[str, ...]
        Fields holding name parts of the people on the ticket.
    closed_statuses : frozenset[str]
        ``Status`` values that count as resolved or closed.
    """

    email: str
    status_reason: str
    resolution: str
    person_names: tuple[str, ...]
    closed_statuses: frozenset[str]
