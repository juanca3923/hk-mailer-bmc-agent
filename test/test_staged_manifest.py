"""Pure parsing of a staging ``manifest.json``: the files to upload and the ones the sender discarded."""

import json

import pytest

from commons.bmc.staged_manifest import parse_manifest


def test_files_keep_their_order_and_description() -> None:
    text = json.dumps({'files': [{'name': 'a.png', 'description': ' una captura '}, {'name': 'b.txt'}]})
    manifest = parse_manifest(text)
    assert manifest is not None
    assert manifest.entries == [('a.png', 'una captura'), ('b.txt', 'b.txt')]
    assert manifest.discarded == []


def test_discarded_files_are_read_with_their_reason() -> None:
    text = json.dumps({'files': [], 'discarded': [{'name': 'x.zip', 'reason': 'extensión no permitida (.zip)'}]})
    manifest = parse_manifest(text)
    assert manifest is not None
    assert manifest.discarded == [('x.zip', 'extensión no permitida (.zip)')]


@pytest.mark.parametrize(
    'text',
    ['no es json', '[]', '{}', '{"files": "nope"}', '{"files": [{"description": "sin nombre"}]}', '{"files": [5]}'],
)
def test_invalid_manifest_is_none(text: str) -> None:
    assert parse_manifest(text) is None
