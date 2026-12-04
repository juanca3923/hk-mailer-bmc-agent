"""Read the notes of a ticket that a requester may see (public, not secure, general information)."""

from __future__ import annotations

from commons.bmc.ar_query_builder import ArQueryBuilder
from config.bmc_settings import BmcSettings
from constants.bmc.fields import (
    AR_FIELD_INCIDENT_NUMBER,
    AR_FIELD_WORK_LOG_AUTHOR_NAME,
    AR_FIELD_WORK_LOG_SECURE,
    AR_FIELD_WORK_LOG_SUBMIT_DATE,
    AR_FIELD_WORK_LOG_SUBMITTER,
    AR_FIELD_WORK_LOG_TEXT,
    AR_FIELD_WORK_LOG_TYPE,
    AR_FIELD_WORK_LOG_VIEW_ACCESS,
    AR_FIELD_WORK_ORDER_ID,
)
from constants.bmc.tickets import (
    DEFAULT_SECURE_WORK_LOG,
    DEFAULT_VIEW_ACCESS,
    DEFAULT_WORK_LOG_TYPE,
    LOOKUP_FETCH_LIMIT,
)
from services.bmc.api_client import BmcClient
from type_defs.enums.bmc import TicketType
from type_defs.models.bmc.ar_api import BmcEntryListResponse, parse_entry_list

_RETURNED_FIELDS = (
    f'values({AR_FIELD_WORK_LOG_TEXT},{AR_FIELD_WORK_LOG_SUBMIT_DATE},'
    f'{AR_FIELD_WORK_LOG_SUBMITTER},{AR_FIELD_WORK_LOG_AUTHOR_NAME})'
)


async def search_ticket_notes(
    client: BmcClient,
    settings: BmcSettings,
    ticket_type: TicketType,
    ticket_number: str,
) -> BmcEntryListResponse:
    """Search the notes a requester may see, newest first, with only their text and author fields.

    Parameters
    ----------
    client : BmcClient
        BMC HTTP client.
    settings : BmcSettings
        Form names.
    ticket_type : TicketType
        Incident (``HPD:WorkLog``) or work order (``WOI:WorkInfo``).
    ticket_number : str
        Incident Number or Work Order ID the notes belong to.

    Returns
    -------
    BmcEntryListResponse
        At most ``LOOKUP_FETCH_LIMIT`` entries.

    Raises
    ------
    MCPClientError
        On HTTP or parse errors.
    """
    is_incident = ticket_type is TicketType.INCIDENT
    form = settings.form_incident_work_log if is_incident else settings.form_work_info
    link_field = AR_FIELD_INCIDENT_NUMBER if is_incident else AR_FIELD_WORK_ORDER_ID
    qualification = ' AND '.join(
        (
            ArQueryBuilder.equals(link_field, ticket_number),
            ArQueryBuilder.equals(AR_FIELD_WORK_LOG_VIEW_ACCESS, DEFAULT_VIEW_ACCESS),
            ArQueryBuilder.equals(AR_FIELD_WORK_LOG_SECURE, DEFAULT_SECURE_WORK_LOG),
            ArQueryBuilder.equals(AR_FIELD_WORK_LOG_TYPE, DEFAULT_WORK_LOG_TYPE),
        )
    )
    params = {
        'q': qualification,
        'fields': _RETURNED_FIELDS,
        'sort': f'{AR_FIELD_WORK_LOG_SUBMIT_DATE}.desc',
        'limit': str(LOOKUP_FETCH_LIMIT),
    }
    payload = await client.get_json(client.entry_path(form), params=params)
    return parse_entry_list(payload)
