"""Name the agent takes ownership of a ticket with: the First and Last Name of its own BMC user."""

from __future__ import annotations

from commons.bmc.ar_query_builder import ArQueryBuilder
from config.bmc_settings import BmcSettings
from constants.bmc.fields import (
    AR_FIELD_PEOPLE_FIRST_NAME,
    AR_FIELD_PEOPLE_LAST_NAME,
    AR_FIELD_PEOPLE_LOGIN_ID,
    AR_FIELD_PEOPLE_STATUS,
)
from constants.bmc.messages import USER_ERROR_MESSAGE_ASSIGNEE_NOT_RESOLVED
from constants.bmc.tickets import PEOPLE_STATUS_ENABLED
from exception.mcp import MCPClientError
from services.bmc.api_client import BmcClient
from type_defs.models.bmc.ar_api import parse_entry_list

_RETURNED_FIELDS = (
    f'values({AR_FIELD_PEOPLE_FIRST_NAME},{AR_FIELD_PEOPLE_LAST_NAME},{AR_FIELD_PEOPLE_STATUS})'
)


class ServiceIdentity:
    """Resolve, once, the display name of the agent's own BMC user for the ownership step of a close.

    BMC takes the assignee of a ticket by the person's name (``ASCHG`` in a work order, ``Assignee`` in an
    incident), so it is built from the ``CTM:People`` record whose ``Remedy Login ID`` is ``BMC_USERNAME``. The name
    is kept in this instance (never in a module variable); a failed lookup is not kept, so the next close tries again.

    Attributes
    ----------
    _client : BmcClient
        Authenticated BMC HTTP client.
    _settings : BmcSettings
        Login and ``CTM:People`` form name.
    _name : str | None
        Resolved name; ``None`` until a lookup succeeds.
    """

    def __init__(self, client: BmcClient, settings: BmcSettings) -> None:
        self._client = client
        self._settings = settings
        self._name: str | None = None

    async def assignee_name(self) -> str:
        """Return ``First Name`` + ``Last Name`` of the service user, looking it up on the first call.

        Returns
        -------
        str
            The name BMC knows the agent by (e.g. ``nia correo``).

        Raises
        ------
        MCPClientError
            When BMC fails, or the user is not exactly one enabled person with first and last name.
        """
        if self._name is None:
            self._name = await self._lookup()
        return self._name

    async def _lookup(self) -> str:
        """Query ``CTM:People`` by login and join the name, failing closed on anything unexpected."""
        path = self._client.entry_path(self._settings.form_people_query)
        qualification = ArQueryBuilder.equals(AR_FIELD_PEOPLE_LOGIN_ID, self._settings.username)
        payload = await self._client.get_json(path, params={'q': qualification, 'fields': _RETURNED_FIELDS})
        entries = parse_entry_list(payload).entries
        if len(entries) != 1:
            raise MCPClientError(USER_ERROR_MESSAGE_ASSIGNEE_NOT_RESOLVED)
        values = entries[0].values
        first_name = values.get_str(AR_FIELD_PEOPLE_FIRST_NAME)
        last_name = values.get_str(AR_FIELD_PEOPLE_LAST_NAME)
        enabled = values.get_str(AR_FIELD_PEOPLE_STATUS).lower() == PEOPLE_STATUS_ENABLED
        if not (enabled and first_name and last_name):
            raise MCPClientError(USER_ERROR_MESSAGE_ASSIGNEE_NOT_RESOLVED)
        return f'{first_name} {last_name}'
