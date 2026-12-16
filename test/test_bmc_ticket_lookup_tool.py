"""``bmc_lookup_ticket``: the LLM tool returns the filtered lookup as JSON, and a plain failure when BMC is down."""

from __future__ import annotations

import json

import pytest

from agent.internal_tools import bmc_ticket_lookup_tools
from exception.mcp import MCPClientError
from services.bmc import tool_handler
from test.tool_lookup import all_bmc_tools, bmc_tool
from type_defs.enums.bmc import TicketType
from type_defs.models.bmc.ticket_lookup import TicketClosure, TicketLookupResult

NUMBER = 'INC000000012345'
EMAIL = 'cliente@empresa.com'
FOUND = TicketLookupResult(
    ticket_number=NUMBER,
    ticket_type=TicketType.INCIDENT,
    status='Resuelto',
    abierto=False,
    closure=TicketClosure('Closing', 'Listo'),
    customer_email=EMAIL,
    public_notes=('uno', 'dos'),
)


class FakeSettings:
    username = 'svc_mosaico'


class FakeHandler:
    settings = FakeSettings()
    client = object()


@pytest.fixture(autouse=True)
def _handler(monkeypatch: pytest.MonkeyPatch) -> None:
    tool_handler.get_shared_handler.cache_clear()
    monkeypatch.setattr(tool_handler, 'get_shared_handler', FakeHandler)


def _stub(monkeypatch: pytest.MonkeyPatch, outcome: TicketLookupResult | Exception | None) -> list[tuple[str, str]]:
    seen: list[tuple[str, str]] = []

    async def fake(_client: object, settings: FakeSettings, number: str, email: str) -> TicketLookupResult | None:
        assert settings.username == 'svc_mosaico'
        seen.append((number, email))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(bmc_ticket_lookup_tools, 'lookup_ticket', fake)
    return seen


async def _run(number: str = NUMBER, email: str = EMAIL) -> dict:
    raw = await bmc_tool('bmc_lookup_ticket').ainvoke({'ticket_number': number, 'requester_email': email})
    return json.loads(raw)


async def test_found_ticket_is_returned_with_the_contract_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _stub(monkeypatch, FOUND)

    assert await _run() == {
        'found': True,
        'ticket_number': NUMBER,
        'ticket_type': 'incident',
        'status': 'Resuelto',
        'abierto': False,
        'closure_code': 'Closing',
        'resolution': 'Listo',
        'customer_email': EMAIL,
        'public_notes': ['uno', 'dos'],
    }
    assert seen == [(NUMBER, EMAIL)]


async def test_a_ticket_that_cannot_be_shown_is_exactly_found_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, None)

    assert await _run() == {'found': False}


async def test_bmc_failure_is_reported_as_a_failed_tool_output(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, MCPClientError('sin conexión', status_code=None))

    payload = await _run()

    assert payload['success'] is False
    assert 'found' not in payload


async def test_the_log_never_carries_the_full_email_or_number(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _stub(monkeypatch, FOUND)

    with caplog.at_level('INFO'):
        await _run()

    assert 'bmc_lookup_ticket' in caplog.text
    assert EMAIL not in caplog.text
    assert NUMBER not in caplog.text
    assert 'c***@empresa.com' in caplog.text
    assert 'INC***2345' in caplog.text


def test_tool_schema_takes_only_the_number_and_the_requester_email() -> None:
    assert set(bmc_tool('bmc_lookup_ticket').args) == {'ticket_number', 'requester_email'}


def test_tool_is_registered_with_the_other_bmc_tools() -> None:
    assert 'bmc_lookup_ticket' in {tool.name for tool in all_bmc_tools()}
