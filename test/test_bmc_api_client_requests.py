"""``BmcClient._request_with_retry`` through the public helpers: headers, bodies and the single 401 retry."""

import json
from collections.abc import Callable

import httpx
import pytest

from commons.bmc.multipart_builder import HttpxMultipartParts
from config.bmc_settings import BmcSettings
from constants.bmc.tickets import LOOKUP_FETCH_LIMIT
from exception.mcp import MCPClientError
from services.bmc.api_client import BmcClient
from services.bmc.connection_manager import BmcConnectionManager
from services.bmc.ticket_notes import search_ticket_notes
from type_defs.enums.bmc import TicketType

PATH = '/api/arsys/v1/entry/FORM'
TWO_CALLS = 2


class Refreshes:
    """Counts the token refreshes the client asked for."""

    def __init__(self) -> None:
        self.count = 0
        self.token = 'old'


@pytest.fixture
def refreshes(monkeypatch: pytest.MonkeyPatch) -> Refreshes:
    for name, value in (
        ('BMC_BASE_URL', 'https://bmc.example'),
        ('BMC_USERNAME', 'user'),
        ('BMC_PASSWORD', 'secret'),
    ):
        monkeypatch.setenv(name, value)
    BmcConnectionManager.reset_instance()
    return Refreshes()


def make_client(
    monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes, handler: Callable[[httpx.Request], httpx.Response]
) -> BmcClient:
    """Build a real ``BmcClient`` whose connection manager talks to ``handler`` instead of the network."""
    manager = BmcConnectionManager.instance(BmcSettings())
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url='https://bmc.example')

    async def get_client() -> httpx.AsyncClient:
        return http_client

    def auth_headers() -> dict[str, str]:
        return {'Authorization': f'AR-JWT {refreshes.token}', 'Content-Type': 'application/json'}

    async def invalidate_and_refresh() -> None:
        refreshes.count += 1
        refreshes.token = 'new'

    monkeypatch.setattr(manager, 'get_client', get_client)
    monkeypatch.setattr(manager, 'auth_headers', auth_headers)
    monkeypatch.setattr(manager, 'invalidate_and_refresh', invalidate_and_refresh)
    return BmcClient(BmcSettings(), manager)


async def test_get_sends_the_query_and_the_auth_headers(monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={'entries': []})

    client = make_client(monkeypatch, refreshes, handler)

    result = await client.get_json(PATH, params={'q': "'A' = \"1\""})

    assert result == {'entries': []}
    assert seen[0].method == 'GET'
    assert seen[0].url.params['q'] == "'A' = \"1\""
    assert seen[0].headers['authorization'] == 'AR-JWT old'


async def test_post_sends_the_json_body_and_returns_the_location(
    monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content) == {'values': {'A': 1}}
        assert request.headers['content-type'] == 'application/json'
        return httpx.Response(201, json={'ok': True}, headers={'Location': 'https://bmc.example/x/1'})

    client = make_client(monkeypatch, refreshes, handler)

    body, location = await client.post_json(PATH, json_body={'values': {'A': 1}})

    assert body == {'ok': True}
    assert location == 'https://bmc.example/x/1'


async def test_one_401_refreshes_the_token_and_retries_once(
    monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes
) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(401) if len(calls) == 1 else httpx.Response(200, json={'ok': True})

    client = make_client(monkeypatch, refreshes, handler)

    assert await client.get_json(PATH) == {'ok': True}
    assert refreshes.count == 1
    assert len(calls) == TWO_CALLS


async def test_a_second_401_is_an_error_after_a_single_retry(
    monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes
) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(401)

    client = make_client(monkeypatch, refreshes, handler)

    with pytest.raises(MCPClientError):
        await client.get_json(PATH)

    assert len(calls) == TWO_CALLS
    assert refreshes.count == 1


async def test_multipart_drops_the_json_content_type_so_httpx_sets_the_boundary(
    monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201)

    client = make_client(monkeypatch, refreshes, handler)
    parts: HttpxMultipartParts = {'entry': (None, b'{"values": {}}', 'application/json')}

    response = await client._request_with_retry('POST', PATH, files=parts)

    assert response.status_code == httpx.codes.CREATED
    assert seen[0].headers['content-type'].startswith('multipart/form-data; boundary=')


@pytest.mark.parametrize(
    ('ticket_type', 'form', 'link_field'),
    [
        (TicketType.INCIDENT, 'HPD%3AWorkLog', 'Incident Number'),
        (TicketType.WORK_ORDER, 'WOI%3AWorkInfo', 'Work Order ID'),
    ],
)
async def test_ticket_notes_ask_only_public_general_notes_newest_first(
    monkeypatch: pytest.MonkeyPatch, refreshes: Refreshes, ticket_type: TicketType, form: str, link_field: str
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={'entries': [{'values': {'Detailed Description': 'hola'}}]})

    client = make_client(monkeypatch, refreshes, handler)

    result = await search_ticket_notes(client, BmcSettings(), ticket_type, 'X"1')

    assert result.entries[0].values.get_str('Detailed Description') == 'hola'
    assert form in seen[0].url.raw_path.decode()
    params = seen[0].url.params
    assert params['q'] == (
        f'\'{link_field}\'="X\\"1" AND \'View Access\'="Public" AND \'Secure Work Log\'="No" '
        'AND \'Work Log Type\'="General Information"'
    )
    assert params['sort'] == 'Submit Date.desc'
    assert params['limit'] == str(LOOKUP_FETCH_LIMIT)
    assert 'Detailed Description' in params['fields']
    assert 'Work Log Submitter' in params['fields']
