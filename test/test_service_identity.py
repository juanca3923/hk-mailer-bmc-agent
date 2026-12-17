"""Unit tests for the name the agent takes ownership of a ticket with."""

import pytest

from exception.mcp import MCPClientError
from services.bmc.service_identity import ServiceIdentity


class FakeSettings:
    """Minimal stand-in for BmcSettings: the login and the People form."""

    def __init__(self, username: str = 'nia.correo') -> None:
        self.username = username
        self.form_people_query = 'CTM:People'


class FakeClient:
    """Answers the ``CTM:People`` query with a configurable list of entries."""

    def __init__(self, people: list[dict[str, str]]) -> None:
        self.people = people
        self.calls: list[tuple[str, dict[str, str]]] = []

    @staticmethod
    def entry_path(form_name: str) -> str:
        return form_name

    async def get_json(self, path: str, params: dict[str, str]) -> dict:
        self.calls.append((path, params))
        return {'entries': [{'values': person} for person in self.people]}


def _person(first: str = 'nia', last: str = 'correo', status: str = 'Enabled') -> dict[str, str]:
    return {'First Name': first, 'Last Name': last, 'Profile Status': status}


async def test_joins_first_and_last_name_of_the_service_user() -> None:
    client = FakeClient([_person()])
    identity = ServiceIdentity(client, FakeSettings())  # type: ignore[arg-type]
    assert await identity.assignee_name() == 'nia correo'
    path, params = client.calls[0]
    assert path == 'CTM:People'
    assert params['q'] == '\'Remedy Login ID\'="nia.correo"'


async def test_keeps_the_name_after_the_first_lookup() -> None:
    client = FakeClient([_person()])
    identity = ServiceIdentity(client, FakeSettings())  # type: ignore[arg-type]
    await identity.assignee_name()
    await identity.assignee_name()
    assert len(client.calls) == 1


async def test_each_instance_resolves_on_its_own() -> None:
    first_client = FakeClient([_person()])
    second_client = FakeClient([_person('otro', 'usuario')])
    first = ServiceIdentity(first_client, FakeSettings())  # type: ignore[arg-type]
    second = ServiceIdentity(second_client, FakeSettings())  # type: ignore[arg-type]
    assert await first.assignee_name() == 'nia correo'
    assert await second.assignee_name() == 'otro usuario'


@pytest.mark.parametrize(
    'people',
    [
        [],
        [_person(), _person('otra', 'persona')],
        [_person(status='Offline')],
        [_person(first='')],
        [_person(last='')],
    ],
)
async def test_fails_when_the_person_cannot_be_trusted(people: list[dict[str, str]]) -> None:
    identity = ServiceIdentity(FakeClient(people), FakeSettings())  # type: ignore[arg-type]
    with pytest.raises(MCPClientError) as excinfo:
        await identity.assignee_name()
    assert 'nia.correo' not in excinfo.value.message


async def test_a_failure_is_retried_on_the_next_call() -> None:
    expected_lookups = 2
    client = FakeClient([])
    identity = ServiceIdentity(client, FakeSettings())  # type: ignore[arg-type]
    with pytest.raises(MCPClientError):
        await identity.assignee_name()
    client.people = [_person()]
    assert await identity.assignee_name() == 'nia correo'
    assert len(client.calls) == expected_lookups
