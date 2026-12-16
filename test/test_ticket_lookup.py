"""``lookup_ticket``: what another service may learn about a ticket (status, closure, public notes, no people)."""

from __future__ import annotations

from dataclasses import fields

import pytest

from constants.bmc.tickets import LOOKUP_MAX_NOTES, LOOKUP_NOTE_MAX_CHARS
from services.bmc import ticket_lookup
from services.bmc.ticket_lookup import lookup_ticket
from type_defs.enums.bmc import TicketType
from type_defs.models.bmc.ar_api import BmcEntry, BmcEntryListResponse, BmcEntryValues
from type_defs.models.bmc.ticket_lookup import TicketLookupResult

SERVICE_USER = 'svc_mosaico'
EMAIL = 'cliente@empresa.com'
INCIDENT = 'INC000000012345'
WORK_ORDER = 'WO0000000067890'


def _response(*rows: dict[str, str]) -> BmcEntryListResponse:
    return BmcEntryListResponse(entries=[BmcEntry(values=BmcEntryValues(data=dict(row))) for row in rows])


def _note(text: str, author: str = 'Marta Gómez', login: str = 'mgomez') -> dict[str, str]:
    return {'Detailed Description': text, 'Work Log Submitter': author, 'Submitter': login}


def _incident(**overrides: str) -> dict[str, str]:
    row = {
        'Incident Number': INCIDENT,
        'Status': 'Assigned',
        'Internet E-mail': EMAIL,
        'First Name': 'Carlos',
        'Last Name': 'Ruiz',
        'Assignee': 'Pedro Salazar',
    }
    row.update(overrides)
    return row


def _work_order(**overrides: str) -> dict[str, str]:
    row = {
        'Work Order ID': WORK_ORDER,
        'Status': 'Assigned',
        'Customer Internet E-mail': EMAIL,
        'Customer First Name': 'Carlos',
        'Customer Last Name': 'Ruiz',
    }
    row.update(overrides)
    return row


class FakeClient:
    def __init__(
        self,
        incident: dict[str, str] | None = None,
        work_order: dict[str, str] | None = None,
        notes: list[dict[str, str]] | None = None,
    ) -> None:
        self.incident = incident
        self.work_order = work_order
        self.notes = notes or []
        self.calls: list[str] = []

    async def search_incident(self, incident_number: str) -> BmcEntryListResponse:  # noqa: ARG002
        self.calls.append('incident')
        return _response(*([self.incident] if self.incident else []))

    async def search_work_order(self, work_order_id: str) -> BmcEntryListResponse:  # noqa: ARG002
        self.calls.append('work_order')
        return _response(*([self.work_order] if self.work_order else []))



class FakeSettings:
    username = SERVICE_USER


@pytest.fixture(autouse=True)
def _fake_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_search(
        client: FakeClient, _settings: object, ticket_type: TicketType, _number: str
    ) -> BmcEntryListResponse:
        client.calls.append(f'notes:{ticket_type}')
        return _response(*client.notes)

    monkeypatch.setattr(ticket_lookup, 'search_ticket_notes', fake_search)


async def _lookup(client: FakeClient, number: str = INCIDENT, email: str = EMAIL) -> TicketLookupResult | None:
    return await lookup_ticket(client, FakeSettings(), number, email)  # type: ignore[arg-type]


@pytest.mark.parametrize('number', ['', 'abc', 'INC', 'XX000123', 'INC12 34', "INC1' OR '1'='1", 'WO' + '9' * 30])
async def test_a_number_that_is_not_a_ticket_is_never_searched(number: str) -> None:
    client = FakeClient(incident=_incident())

    assert await _lookup(client, number) is None
    assert client.calls == []


async def test_unknown_ticket_is_not_found() -> None:
    assert await _lookup(FakeClient()) is None


async def test_other_requesters_email_is_not_found_and_notes_are_never_read() -> None:
    client = FakeClient(incident=_incident(), notes=[_note('hola')])

    assert await _lookup(client, email='otro@empresa.com') is None
    assert 'notes:incident' not in client.calls


async def test_email_comparison_ignores_case_and_spaces() -> None:
    result = await _lookup(FakeClient(incident=_incident()), email='  CLIENTE@Empresa.com ')

    assert result is not None
    assert result.customer_email == EMAIL


async def test_lowercase_number_is_normalized() -> None:
    result = await _lookup(FakeClient(incident=_incident()), number=' inc000000012345 ')

    assert result is not None
    assert result.ticket_number == INCIDENT
    assert result.ticket_type is TicketType.INCIDENT


async def test_open_incident_has_no_closure_data() -> None:
    client = FakeClient(incident=_incident(Status_Reason='Closing', Resolution='Se reinició el equipo'))

    result = await _lookup(client)

    assert result is not None
    assert (result.status, result.closure.code, result.closure.resolution) == ('Asignado', None, None)


async def test_resolved_incident_reports_reason_and_resolution() -> None:
    row = _incident(Status='Resolved', Status_Reason='Customer Follow-Up Required', Resolution='Listo')
    client = FakeClient(incident=row)

    result = await _lookup(client)

    assert result is not None
    assert (result.closure.code, result.closure.resolution) == ('Customer Follow-Up Required', 'Listo')


async def test_completed_work_order_uses_its_own_fields_and_form() -> None:
    row = _work_order(Status='Completed', **{'Status Reason': 'Final Review Complete', 'Resolution_wo': 'Hecho'})
    client = FakeClient(work_order=row)

    result = await _lookup(client, number=WORK_ORDER)

    assert result is not None
    assert result.ticket_type is TicketType.WORK_ORDER
    closure = result.closure
    assert (result.status, closure.code, closure.resolution) == ('Completado', 'Final Review Complete', 'Hecho')
    assert client.calls == ['work_order', f'notes:{TicketType.WORK_ORDER}']


async def test_blank_closure_fields_become_none() -> None:
    client = FakeClient(incident=_incident(Status='Closed', Status_Reason='  ', Resolution=''))

    result = await _lookup(client)

    assert result is not None
    assert (result.closure.code, result.closure.resolution) == (None, None)


async def test_resolution_is_masked_and_cut() -> None:
    long_text = 'Contacte a Pedro al 3001234567 o a ayuda@henkia.com. ' + 'x' * 800
    client = FakeClient(incident=_incident(Status='Closed', Resolution=long_text))

    result = await _lookup(client)

    assert result is not None
    assert result.closure.resolution is not None
    assert len(result.closure.resolution) <= LOOKUP_NOTE_MAX_CHARS
    for secret in ('Pedro', '3001234567', 'ayuda@henkia.com'):
        assert secret not in result.closure.resolution


async def test_notes_drop_the_agents_own_and_keep_the_last_ten_in_order() -> None:
    newest_first = [_note(f'respuesta {number}') for number in range(15, 0, -1)]
    newest_first.insert(2, _note('Rest API: nota del agente'))
    newest_first.insert(3, _note('Archivos del correo adjuntos a este ticket: a.txt'))
    newest_first.insert(4, _note('nota del servicio', login=SERVICE_USER))
    newest_first.insert(5, _note('   '))
    client = FakeClient(incident=_incident(), notes=newest_first)

    result = await _lookup(client)

    assert result is not None
    expected = tuple(f'respuesta {number}' for number in range(6, 16))
    assert len(result.public_notes) == LOOKUP_MAX_NOTES
    assert result.public_notes == expected


async def test_service_user_is_recognised_by_either_author_field_ignoring_case() -> None:
    client = FakeClient(
        incident=_incident(),
        notes=[_note('de la mesa'), {'Detailed Description': 'del agente', 'Work Log Submitter': 'SVC_Mosaico'}],
    )

    result = await _lookup(client)

    assert result is not None
    assert result.public_notes == ('de la mesa',)


async def test_notes_hide_emails_phones_and_the_names_of_the_ticket_and_of_the_authors() -> None:
    client = FakeClient(
        incident=_incident(),
        notes=[_note('Marta Gómez: llame a Carlos Ruiz al +57 300 123 4567 o a carlos@empresa.com con Pedro Salazar')],
    )

    result = await _lookup(client)

    assert result is not None
    (note,) = result.public_notes
    for secret in ('Marta', 'Gómez', 'Carlos', 'Ruiz', 'Pedro', 'Salazar', '4567', 'carlos@empresa.com'):
        assert secret not in note


async def test_each_note_is_one_line_and_capped() -> None:
    client = FakeClient(incident=_incident(), notes=[_note('línea uno\n\nlínea dos ' + 'y' * 900)])

    result = await _lookup(client)

    assert result is not None
    (note,) = result.public_notes
    assert '\n' not in note
    assert len(note) <= LOOKUP_NOTE_MAX_CHARS


def test_the_result_has_no_field_that_names_a_person() -> None:
    names = {field.name for field in fields(TicketLookupResult)}

    assert names == {
        'ticket_number',
        'ticket_type',
        'status',
        'abierto',
        'closure',
        'customer_email',
        'public_notes',
    }


@pytest.mark.parametrize(
    ('raw_status', 'label', 'is_open'),
    [
        ('New', 'Nuevo', True),
        ('Assigned', 'Asignado', True),
        ('In Progress', 'En curso', True),
        ('Pending', 'Pendiente', True),
        ('Resolved', 'Resuelto', False),
        ('Closed', 'Cerrado', False),
        ('Cancelled', 'Cancelado', False),
    ],
)
async def test_incident_status_is_in_spanish_with_the_open_flag(raw_status: str, label: str, is_open: bool) -> None:
    result = await _lookup(FakeClient(incident=_incident(Status=raw_status)))

    assert result is not None
    assert (result.status, result.abierto) == (label, is_open)


@pytest.mark.parametrize(
    ('raw_status', 'label', 'is_open'),
    [
        ('Assigned', 'Asignado', True),
        ('Waiting Approval', 'En espera de aprobación', True),
        ('Planning', 'En planificación', True),
        ('In Progress', 'En curso', True),
        ('Completed', 'Completado', False),
        ('Rejected', 'Rechazado', False),
        ('Cancelled', 'Cancelado', False),
        ('Closed', 'Cerrado', False),
    ],
)
async def test_work_order_status_is_in_spanish_with_the_open_flag(raw_status: str, label: str, is_open: bool) -> None:
    result = await _lookup(FakeClient(work_order=_work_order(Status=raw_status)), number=WORK_ORDER)

    assert result is not None
    assert (result.status, result.abierto) == (label, is_open)


async def test_unknown_status_is_kept_as_is_and_counts_as_open() -> None:
    result = await _lookup(FakeClient(incident=_incident(Status='Estado Nuevo De BMC')))

    assert result is not None
    assert (result.status, result.abierto) == ('Estado Nuevo De BMC', True)


async def test_cancelled_ticket_is_not_open_but_has_no_closure_data() -> None:
    result = await _lookup(FakeClient(incident=_incident(Status='Cancelled', Resolution='x', Status_Reason='y')))

    assert result is not None
    assert (result.abierto, result.closure.code, result.closure.resolution) == (False, None, None)
