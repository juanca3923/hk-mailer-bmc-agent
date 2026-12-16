"""Look a ticket up for another service: only status, closure and public notes, never people.

The caller must prove it knows the requester: the ticket is returned only when the email it sends matches the
one stored in BMC. Anything else (invalid number, unknown ticket, other requester) gives the same ``None``.
"""

from __future__ import annotations

import hmac

from commons.text.masking import collapse_to_line, mask_contact_data, mask_names
from config.bmc_settings import BmcSettings
from constants.bmc.fields import (
    AR_FIELD_STATUS,
    AR_FIELD_WORK_LOG_AUTHOR_NAME,
    AR_FIELD_WORK_LOG_SUBMITTER,
    AR_FIELD_WORK_LOG_TEXT,
)
from constants.bmc.tickets import (
    LOOKUP_FIELDS_BY_TYPE,
    LOOKUP_MAX_NOTES,
    LOOKUP_NOTE_MAX_CHARS,
    LOOKUP_RESOLUTION_MAX_CHARS,
    OWN_NOTE_PREFIXES,
    TICKET_NUMBER_PATTERN,
)
from services.bmc.api_client import BmcClient
from services.bmc.ticket_notes import search_ticket_notes
from type_defs.enums.bmc import TicketType
from type_defs.models.bmc.ar_api import BmcEntry, BmcEntryValues
from type_defs.models.bmc.ticket_lookup import TicketClosure, TicketLookupFields, TicketLookupResult

_PREFIX_TO_TYPE = {'INC': TicketType.INCIDENT, 'WO': TicketType.WORK_ORDER}


def _parse_ticket_number(raw_number: str) -> tuple[TicketType, str] | None:
    """Return the ticket kind and the normalized number, or ``None`` when it is not a ticket number."""
    match = TICKET_NUMBER_PATTERN.match(raw_number.strip().upper())
    if match is None:
        return None
    return _PREFIX_TO_TYPE[match.group('prefix')], match.group(0)


async def _find_ticket(client: BmcClient, ticket_type: TicketType, number: str) -> BmcEntryValues | None:
    """Search the ticket in the form of its kind and return its values, if any."""
    if ticket_type is TicketType.INCIDENT:
        response = await client.search_incident(number)
    else:
        response = await client.search_work_order(number)
    return response.first_values()


def _same_email(stored: str, claimed: str) -> bool:
    """Compare two emails in constant time, ignoring case and surrounding spaces."""
    return hmac.compare_digest(stored.strip().lower().encode(), claimed.strip().lower().encode())


def _is_help_desk_note(entry: BmcEntry, service_username: str) -> bool:
    """Say whether a note is a human reply: not empty, not written by this agent."""
    values = entry.values
    text = values.get_str(AR_FIELD_WORK_LOG_TEXT).strip()
    authors = {
        values.get_str(AR_FIELD_WORK_LOG_SUBMITTER).strip().lower(),
        values.get_str(AR_FIELD_WORK_LOG_AUTHOR_NAME).strip().lower(),
    }
    written_by_agent = service_username.strip().lower() in authors or text.startswith(OWN_NOTE_PREFIXES)
    return bool(text) and not written_by_agent


def _known_names(ticket: BmcEntryValues, fields: TicketLookupFields, notes: list[BmcEntry]) -> list[str]:
    """Names to hide: the people on the ticket and the authors of its notes."""
    names = [ticket.get_str(field_name) for field_name in fields.person_names]
    for note in notes:
        names.append(note.values.get_str(AR_FIELD_WORK_LOG_AUTHOR_NAME))
        names.append(note.values.get_str(AR_FIELD_WORK_LOG_SUBMITTER))
    return names


def _clean(text: str, names: list[str], max_chars: int) -> str:
    """Hide contact data and known names, then put the text on one line of bounded length."""
    return collapse_to_line(mask_names(mask_contact_data(text), names), max_chars)


def _public_notes(notes: list[BmcEntry], names: list[str], service_username: str) -> tuple[str, ...]:
    """Last help desk notes (BMC gives them newest first), cleaned and in chronological order."""
    help_desk = [note for note in notes if _is_help_desk_note(note, service_username)]
    latest = help_desk[:LOOKUP_MAX_NOTES]
    texts = [_clean(note.values.get_str(AR_FIELD_WORK_LOG_TEXT), names, LOOKUP_NOTE_MAX_CHARS) for note in latest]
    return tuple(reversed(texts))


def _closure_of(ticket: BmcEntryValues, fields: TicketLookupFields, names: list[str]) -> TicketClosure:
    """Closure code and resolution of a resolved or closed ticket; ``None`` in each otherwise or when blank."""
    if ticket.get_str(AR_FIELD_STATUS) not in fields.closed_statuses:
        return TicketClosure(None, None)
    reason = ticket.get_str(fields.status_reason).strip()
    resolution = ticket.get_str(fields.resolution)
    return TicketClosure(
        collapse_to_line(reason, LOOKUP_NOTE_MAX_CHARS) or None,
        _clean(resolution, names, LOOKUP_RESOLUTION_MAX_CHARS) or None,
    )


async def lookup_ticket(
    client: BmcClient,
    settings: BmcSettings,
    ticket_number: str,
    requester_email: str,
) -> TicketLookupResult | None:
    """Return what another service may know about a ticket, or ``None`` when it may not know anything.

    Parameters
    ----------
    client : BmcClient
        BMC HTTP client.
    settings : BmcSettings
        BMC form names and the account of this agent (its own notes are left out).
    ticket_number : str
        ``INC`` or ``WO`` number as the requester wrote it.
    requester_email : str
        Email the caller claims opened the ticket; it must match the one stored in BMC.

    Returns
    -------
    TicketLookupResult | None
        ``None`` for an invalid number, an unknown ticket or a different requester (indistinguishable).

    Raises
    ------
    MCPClientError
        When BMC cannot be queried.
    """
    parsed = _parse_ticket_number(ticket_number)
    if parsed is None:
        return None
    ticket_type, number = parsed
    fields = LOOKUP_FIELDS_BY_TYPE[ticket_type]
    ticket = await _find_ticket(client, ticket_type, number)
    stored_email = ticket.get_str(fields.email) if ticket else ''
    if ticket is None or not stored_email or not _same_email(stored_email, requester_email):
        return None
    notes = (await search_ticket_notes(client, settings, ticket_type, number)).entries
    names = _known_names(ticket, fields, notes)
    raw_status = ticket.get_str(AR_FIELD_STATUS)
    return TicketLookupResult(
        ticket_number=number,
        ticket_type=ticket_type,
        status=fields.status_labels.get(raw_status, raw_status),
        abierto=raw_status not in fields.finished_statuses,
        closure=_closure_of(ticket, fields, names),
        customer_email=stored_email,
        public_notes=_public_notes(notes, names, settings.username),
    )
