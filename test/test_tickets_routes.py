"""``POST /tickets/lookup``: shared key, identical "not found", no leaks and a floor on the response time."""

from __future__ import annotations

import time
from http import HTTPStatus

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from exception.mcp import MCPClientError
from http_api.routers import tickets_routes
from services.bmc import tool_handler
from type_defs.enums.bmc import TicketType
from type_defs.models.bmc.ticket_lookup import TicketLookupResult

KEY = 'clave-de-prueba'
NUMBER = 'INC000000012345'
EMAIL = 'cliente@empresa.com'
NOT_FOUND = {'found': False}
MIN_SECONDS = 0.3
TIMER_TOLERANCE = 0.01
FOUND = TicketLookupResult(
    ticket_number=NUMBER,
    ticket_type=TicketType.INCIDENT,
    status='Resolved',
    closure_code=None,
    resolution='Listo',
    customer_email=EMAIL,
    public_notes=('uno', 'dos'),
)


class FakeSettings:
    def __init__(self, verify_api_key: str) -> None:
        self.verify_api_key = verify_api_key
        self.username = 'svc_mosaico'


class FakeHandler:
    def __init__(self, verify_api_key: str = KEY) -> None:
        self.settings = FakeSettings(verify_api_key)
        self.client = object()


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tickets_routes, 'LOOKUP_MIN_SECONDS', 0.0)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(tool_handler, 'get_shared_handler', FakeHandler)
    app = FastAPI()
    app.include_router(tickets_routes.router)
    return TestClient(app)


def _stub(monkeypatch: pytest.MonkeyPatch, outcome: TicketLookupResult | Exception | None) -> list[tuple[str, str]]:
    seen: list[tuple[str, str]] = []

    async def fake(_client: object, settings: FakeSettings, number: str, email: str) -> TicketLookupResult | None:
        assert settings.username == 'svc_mosaico'
        seen.append((number, email))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(tickets_routes, 'lookup_ticket', fake)
    return seen


def _post(client: TestClient, key: str | None = KEY, number: str = NUMBER, email: str = EMAIL) -> object:
    headers = {} if key is None else {'X-API-Key': key}
    return client.post('/tickets/lookup', json={'ticket_number': number, 'requester_email': email}, headers=headers)


def test_found_ticket_returns_the_contract(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _stub(monkeypatch, FOUND)

    response = _post(client)

    assert response.status_code == HTTPStatus.OK  # type: ignore[attr-defined]
    assert response.json() == {  # type: ignore[attr-defined]
        'found': True,
        'ticket_number': NUMBER,
        'ticket_type': 'incident',
        'status': 'Resolved',
        'closure_code': None,
        'resolution': 'Listo',
        'customer_email': EMAIL,
        'public_notes': ['uno', 'dos'],
    }
    assert seen == [(NUMBER, EMAIL)]


def test_not_found_is_exactly_found_false(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, None)

    response = _post(client)

    assert response.status_code == HTTPStatus.OK  # type: ignore[attr-defined]
    assert response.json() == NOT_FOUND  # type: ignore[attr-defined]


@pytest.mark.parametrize('key', [None, 'otra-clave', ''])
def test_missing_or_wrong_key_is_rejected_without_searching(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, key: str | None
) -> None:
    seen = _stub(monkeypatch, FOUND)

    assert _post(client, key).status_code == HTTPStatus.UNAUTHORIZED  # type: ignore[attr-defined]
    assert seen == []


def test_without_a_configured_key_the_endpoint_is_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tool_handler, 'get_shared_handler', lambda: FakeHandler(verify_api_key=''))
    seen = _stub(monkeypatch, FOUND)
    app = FastAPI()
    app.include_router(tickets_routes.router)

    assert _post(TestClient(app), key='').status_code == HTTPStatus.SERVICE_UNAVAILABLE  # type: ignore[attr-defined]
    assert seen == []


def test_bmc_failure_is_a_bad_gateway_without_leaking_the_message(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub(monkeypatch, MCPClientError('token secreto caducado'))

    response = _post(client)

    assert response.status_code == HTTPStatus.BAD_GATEWAY  # type: ignore[attr-defined]
    assert 'secreto' not in response.text  # type: ignore[attr-defined]


@pytest.mark.parametrize(('number', 'email'), [('', EMAIL), (NUMBER, '   ')])
def test_blank_values_are_a_validation_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, number: str, email: str
) -> None:
    seen = _stub(monkeypatch, FOUND)

    assert _post(client, number=number, email=email).status_code == HTTPStatus.UNPROCESSABLE_ENTITY  # type: ignore[attr-defined]
    assert seen == []


def test_the_log_never_carries_the_full_email_or_number(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _stub(monkeypatch, FOUND)
    tickets_routes.logger.propagate = True

    with caplog.at_level('INFO'):
        _post(client)

    assert 'tickets/lookup' in caplog.text
    assert EMAIL not in caplog.text
    assert NUMBER not in caplog.text
    assert 'c***@empresa.com' in caplog.text
    assert 'INC***2345' in caplog.text


@pytest.mark.parametrize('outcome', [None, FOUND])
def test_every_answer_takes_at_least_the_minimum_time(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, outcome: TicketLookupResult | None
) -> None:
    monkeypatch.setattr(tickets_routes, 'LOOKUP_MIN_SECONDS', MIN_SECONDS)
    _stub(monkeypatch, outcome)

    started = time.monotonic()
    _post(client)

    assert time.monotonic() - started >= MIN_SECONDS - TIMER_TOLERANCE
