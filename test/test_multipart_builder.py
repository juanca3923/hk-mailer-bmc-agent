"""WorkInfo multipart: every attachment is named in its own field and sent as its own part."""

import json

import pytest

from commons.bmc.multipart_builder import AttachmentPart, MultipartBuilder
from type_defs.models.bmc.ar_values import WorkInfoWorkOrderValues


def values() -> WorkInfoWorkOrderValues:
    return WorkInfoWorkOrderValues(work_order_id='WO1', detailed_description='nota')


def entry_values(body: object) -> dict:
    parts = body.as_httpx_files()  # type: ignore[attr-defined]
    return json.loads(parts['entry'][1])['values']


def test_note_without_attachment_has_only_the_entry_part() -> None:
    body = MultipartBuilder.build(values())
    assert list(body.as_httpx_files()) == ['entry']
    assert 'z2AF Work Log01' not in entry_values(body)


def test_attachment_name_is_the_visible_name_not_a_placeholder() -> None:
    part = AttachmentPart('captura.png', b'png', 'image/png', display_name='adjunto_1.png')
    body = MultipartBuilder.build(values(), [part])
    parts = body.as_httpx_files()
    assert entry_values(body)['z2AF Work Log01'] == 'adjunto_1.png'
    assert parts['attach-z2AF Work Log01'] == ('adjunto_1.png', b'png', 'image/png')


def test_display_name_defaults_to_the_real_file_name() -> None:
    body = MultipartBuilder.build(values(), [AttachmentPart('informe.pdf', b'x')])
    assert entry_values(body)['z2AF Work Log01'] == 'informe.pdf'


def test_up_to_three_attachments_use_the_three_fields_in_order() -> None:
    parts = [AttachmentPart(f'a{index}.txt', b'x', display_name=f'adjunto_{index}.txt') for index in (1, 2, 3)]
    body = MultipartBuilder.build(values(), parts)
    entry = entry_values(body)
    shown = [entry[f'z2AF Work Log0{index}'] for index in (1, 2, 3)]
    assert shown == ['adjunto_1.txt', 'adjunto_2.txt', 'adjunto_3.txt']
    assert sorted(body.as_httpx_files()) == [
        'attach-z2AF Work Log01',
        'attach-z2AF Work Log02',
        'attach-z2AF Work Log03',
        'entry',
    ]


def test_more_than_three_attachments_are_rejected() -> None:
    with pytest.raises(ValueError, match='3'):
        MultipartBuilder.build(values(), [AttachmentPart(f'a{index}.txt', b'x') for index in range(4)])
