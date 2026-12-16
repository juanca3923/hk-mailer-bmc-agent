"""Result of looking a ticket up for another service: status, closure and public notes, no people."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import NamedTuple

from type_defs.enums.bmc import TicketType


class TicketClosure(NamedTuple):
    """Closure data of a resolved or closed ticket; both are ``None`` while it is open or when BMC has none.

    Attributes
    ----------
    code : str | None
        BMC status reason (the closure code).
    resolution : str | None
        Resolution text, masked and cut.
    """

    code: str | None
    resolution: str | None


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
        BMC ``Status`` in Spanish (the raw value when BMC adds a status this agent does not know).
    abierto : bool
        ``False`` when the ticket is resolved, completed, closed, cancelled or rejected. The name is part of the
        contract with the mailer.
    closure : TicketClosure
        Closure code and resolution, only when the ticket is resolved or closed.
    customer_email : str
        Requester email as stored in BMC.
    public_notes : tuple[str, ...]
        Latest public notes, chronological, one line each, masked and cut.
    """

    ticket_number: str
    ticket_type: TicketType
    status: str
    abierto: bool
    closure: TicketClosure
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
        ``Status`` values that count as resolved or closed (the closure data is only given for them).
    finished_statuses : frozenset[str]
        ``Status`` values of a ticket that is no longer open.
    status_labels : Mapping[str, str]
        Spanish label of each ``Status`` value.
    """

    email: str
    status_reason: str
    resolution: str
    person_names: tuple[str, ...]
    closed_statuses: frozenset[str]
    finished_statuses: frozenset[str]
    status_labels: Mapping[str, str]
