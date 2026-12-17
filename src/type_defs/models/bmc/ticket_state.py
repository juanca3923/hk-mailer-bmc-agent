"""Fields of a ticket read from a search for the write guards."""

from __future__ import annotations

from typing import NamedTuple


class TicketState(NamedTuple):
    """Fields read from a ticket search needed by the write guards.

    Attributes
    ----------
    request_id : str
        AR Request ID used for subsequent PUTs.
    status : str
        Current ``Status`` value.
    submitter : str
        Current ``Submitter`` value (who opened the ticket in BMC).
    assignee : str
        Name of the person the ticket is assigned to; empty when nobody has it.
    """

    request_id: str
    status: str
    submitter: str
    assignee: str
