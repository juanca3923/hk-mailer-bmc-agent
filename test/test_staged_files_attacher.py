"""``StagedFilesAttacher``: sube a un ticket los archivos que otro agente dejó en la carpeta compartida.

El mailer escribe ``<BMC_ATTACHMENT_BASE_DIR>/<staging_id>/`` con los archivos y un ``manifest.json``
(``{"files": [{"name": ..., "description": ...}]}``). El BMC solo recibe el ``staging_id``: nunca los bytes.
"""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from constants.bmc.messages import (
    USER_ERROR_MESSAGE_ATTACHMENT_NOT_CONFIGURED,
    USER_ERROR_MESSAGE_NETWORK,
    USER_ERROR_MESSAGE_TIMEOUT,
    USER_ERROR_MESSAGE_WRITE_DISABLED,
)
from services.bmc.staged_files import StagedFilesAttacher
from type_defs.models.bmc.outputs import BaseOutput

STAGING_ID = '0b9f2c1e-7a54-4c1d-9d0e-3f6a1b2c4d5e'
MAX_BYTES = 100
MAX_PER_NOTE = 3
TWO_NOTES = 2
MAX_DISCARDED_LINE = 400


class FakeWriter:
    """Records every batch (one ticket note with up to three files) and standalone note.

    ``failures`` maps an original file name to the output returned for any batch that includes it.
    """

    def __init__(self, failures: dict[str, BaseOutput] | None = None) -> None:
        self.failures = failures or {}
        self.batches: list[list[tuple[str, str]]] = []  # per batch: (original name, shown name)
        self.batch_notes: list[str] = []
        self.notes: list[str] = []

    @property
    def shown(self) -> list[str]:
        return [shown for batch in self.batches for _, shown in batch]

    async def attach_batch(self, files: Sequence[tuple[str, str]], note_text: str) -> BaseOutput:
        names = [(Path(path).name, shown) for path, shown in files]
        for original, _ in names:
            if original in self.failures:
                return self.failures[original]
        self.batches.append(names)
        self.batch_notes.append(note_text)
        return BaseOutput(success=True, message='ok')

    async def note(self, note_text: str) -> BaseOutput:
        self.notes.append(note_text)
        return BaseOutput(success=True, message='ok')


@pytest.fixture
def base(tmp_path: Path) -> Path:
    folder = tmp_path / 'shared'
    folder.mkdir()
    return folder


def stage(base: Path, files: dict[str, bytes], manifest: object | None = None) -> None:
    """Create ``<base>/<STAGING_ID>`` with ``files`` and a manifest (default: one entry per file)."""
    folder = base / STAGING_ID
    folder.mkdir()
    for name, content in files.items():
        (folder / name).write_bytes(content)
    if manifest is None:
        manifest = {'files': [{'name': name, 'description': f'desc {name}'} for name in files]}
    (folder / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')


def make(base: Path | None, writer: FakeWriter, allowed: frozenset[str] | None = None) -> StagedFilesAttacher:
    return StagedFilesAttacher(writer, base_dir=base, max_bytes=MAX_BYTES, allowed_extensions=allowed)


def report(result: BaseOutput) -> dict[str, list]:
    return json.loads(result.message)


async def test_original_email_and_attachments_get_their_final_names_in_one_note(base: Path) -> None:
    stage(base, {'correo_original.eml': b'eml', 'captura.PNG': b'png', 'informe.pdf': b'pdf'})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert result.success is True
    assert len(writer.batches) == 1
    assert writer.batches[0] == [
        ('correo_original.eml', 'mensajeOriginal.eml'),
        ('captura.PNG', 'adjunto_1.png'),
        ('informe.pdf', 'adjunto_2.pdf'),
    ]
    assert report(result)['attached'] == ['mensajeOriginal.eml', 'adjunto_1.png', 'adjunto_2.pdf']
    assert 'mensajeOriginal.eml: desc correo_original.eml' in writer.batch_notes[0]
    assert 'adjunto_1.png: desc captura.PNG' in writer.batch_notes[0]
    assert writer.notes == []


async def test_more_than_three_files_make_one_note_per_three(base: Path) -> None:
    names = ['correo_original.eml', 'a.png', 'b.png', 'c.png', 'd.png']
    stage(base, {name: b'x' for name in names})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert [len(batch) for batch in writer.batches] == [MAX_PER_NOTE, 2]
    assert writer.shown == ['mensajeOriginal.eml', 'adjunto_1.png', 'adjunto_2.png', 'adjunto_3.png', 'adjunto_4.png']
    assert result.success is True


async def test_file_without_description_uses_its_name_in_the_note(base: Path) -> None:
    stage(base, {'a.log': b'x'}, manifest={'files': [{'name': 'a.log'}]})
    writer = FakeWriter()
    await make(base, writer).attach(STAGING_ID)
    assert '- adjunto_1.log: a.log' in writer.batch_notes[0]


async def test_oversized_file_is_listed_with_its_reason_in_the_same_note(base: Path) -> None:
    stage(base, {'ok.png': b'x', 'grande.bin': b'0' * (MAX_BYTES + 1), 'otro.bin': b'0' * (MAX_BYTES + 5)})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.shown == ['adjunto_1.png']
    assert writer.notes == []  # the skipped files travel in the last upload note, not in a separate one
    note = writer.batch_notes[0]
    assert 'No se adjuntaron estos archivos del correo:' in note
    assert 'grande.bin: supera el tamaño máximo permitido' in note
    assert 'otro.bin: supera el tamaño máximo permitido' in note
    skipped = report(result)['skipped']
    assert {(item['name'], item['reason']) for item in skipped} == {
        ('grande.bin', 'too_large'),
        ('otro.bin', 'too_large'),
    }
    assert result.success is True


async def test_skipped_files_go_in_the_last_note_when_there_are_several(base: Path) -> None:
    stage(base, {'a.png': b'x', 'b.png': b'x', 'c.png': b'x', 'd.png': b'x', 'virus.exe': b'x'})
    writer = FakeWriter()

    await make(base, writer, allowed=frozenset({'png'})).attach(STAGING_ID)

    assert len(writer.batch_notes) == TWO_NOTES
    assert 'No se adjuntaron' not in writer.batch_notes[0]
    assert 'virus.exe: extensión no permitida (.exe)' in writer.batch_notes[1]


async def test_when_nothing_can_be_attached_one_note_lists_every_file(base: Path) -> None:
    stage(base, {'virus.exe': b'x'}, manifest={'files': [{'name': 'virus.exe'}, {'name': 'falta.txt'}]})
    writer = FakeWriter()

    result = await make(base, writer, allowed=frozenset({'txt'})).attach(STAGING_ID)

    assert writer.batches == []
    assert len(writer.notes) == 1
    assert 'virus.exe: extensión no permitida (.exe)' in writer.notes[0]
    assert 'falta.txt: no se encontró en la carpeta compartida' in writer.notes[0]
    assert result.success is True


async def test_file_listed_but_missing_is_skipped(base: Path) -> None:
    stage(base, {'esta.txt': b'x'}, manifest={'files': [{'name': 'esta.txt'}, {'name': 'falta.txt'}]})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.shown == ['adjunto_1.txt']
    assert {(item['name'], item['reason']) for item in report(result)['skipped']} == {('falta.txt', 'missing')}
    assert 'falta.txt: no se encontró' in writer.batch_notes[0]


@pytest.mark.parametrize('name', ['../secreto.txt', 'sub/a.txt', '/etc/passwd', '..', '.', '.oculto', 'a\\b.txt'])
async def test_manifest_names_with_path_parts_are_never_uploaded(base: Path, name: str) -> None:
    stage(base, {'bueno.txt': b'x'}, manifest={'files': [{'name': 'bueno.txt'}, {'name': name}]})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert [original for batch in writer.batches for original, _ in batch] == ['bueno.txt']
    assert {(item['name'], item['reason']) for item in report(result)['skipped']} == {(name, 'invalid_name')}
    assert f'{name}: el nombre del archivo no es válido' in writer.batch_notes[0]


async def test_symlink_in_staging_folder_is_not_uploaded(base: Path, tmp_path: Path) -> None:
    secret = tmp_path / 'secret.env'
    secret.write_bytes(b'TOKEN=1')
    stage(base, {'bueno.txt': b'x'}, manifest={'files': [{'name': 'bueno.txt'}, {'name': 'enlace.txt'}]})
    (base / STAGING_ID / 'enlace.txt').symlink_to(secret)
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.shown == ['adjunto_1.txt']
    assert {item['name'] for item in report(result)['skipped']} == {'enlace.txt'}
    assert 'enlace.txt: ruta no permitida' in writer.batch_notes[0]


@pytest.mark.parametrize('staging_id', ['../x', '/etc', 'a/b', '', 'corto', 'x' * 65, 'con espacio 1234'])
async def test_invalid_staging_id_is_rejected_without_touching_disk_or_ticket(base: Path, staging_id: str) -> None:
    writer = FakeWriter()

    result = await make(base, writer).attach(staging_id)

    assert result.success is False
    assert writer.batches == []
    assert writer.notes == []


async def test_missing_staging_folder_fails(base: Path) -> None:
    writer = FakeWriter()
    result = await make(base, writer).attach(STAGING_ID)
    assert result.success is False
    assert writer.batches == []


INVALID_MANIFESTS = ['no es json', '{"files": "nope"}', '[]', '{"files": [{"description": "sin nombre"}]}']


@pytest.mark.parametrize('content', INVALID_MANIFESTS)
async def test_invalid_manifest_fails(base: Path, content: str) -> None:
    stage(base, {'a.txt': b'x'})
    (base / STAGING_ID / 'manifest.json').write_text(content, encoding='utf-8')
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert result.success is False
    assert writer.batches == []


async def test_base_dir_not_configured_fails(base: Path) -> None:
    stage(base, {'a.txt': b'x'})
    result = await make(None, FakeWriter()).attach(STAGING_ID)
    assert result.success is False
    assert result.message == USER_ERROR_MESSAGE_ATTACHMENT_NOT_CONFIGURED


async def test_when_a_note_fails_each_file_is_retried_alone_and_only_the_bad_one_is_discarded(base: Path) -> None:
    stage(base, {'a.txt': b'x', 'b.txt': b'x', 'c.txt': b'x'})
    writer = FakeWriter(failures={'b.txt': BaseOutput(success=False, message='Error: BMC 500')})

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.shown == ['adjunto_1.txt', 'adjunto_3.txt']  # b.txt (adjunto_2) never made it
    assert result.success is False
    failed = report(result)['failed']
    assert [item['name'] for item in failed] == ['b.txt']
    assert 'plataforma' in failed[0]['detail']
    assert len(writer.notes) == 1
    assert 'b.txt: la plataforma (BMC) falló al adjuntarlo' in writer.notes[0]


async def test_failure_reason_tells_a_timeout_from_a_network_error(base: Path) -> None:
    stage(base, {'a.txt': b'x', 'b.txt': b'x'})
    writer = FakeWriter(
        failures={
            'a.txt': BaseOutput(success=False, message=USER_ERROR_MESSAGE_TIMEOUT),
            'b.txt': BaseOutput(success=False, message=USER_ERROR_MESSAGE_NETWORK),
        }
    )

    await make(base, writer).attach(STAGING_ID)

    assert 'a.txt: el servicio de BMC no respondió a tiempo al adjuntarlo' in writer.notes[0]
    assert 'b.txt: no hubo conexión con BMC al intentar adjuntarlo' in writer.notes[0]


async def test_earlier_failures_are_listed_in_the_last_note_that_goes_through(base: Path) -> None:
    stage(base, {'a.txt': b'x', 'b.txt': b'x', 'c.txt': b'x', 'd.txt': b'x'})
    writer = FakeWriter(failures={'a.txt': BaseOutput(success=False, message='Error: BMC 500')})

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.shown == ['adjunto_2.txt', 'adjunto_3.txt', 'adjunto_4.txt']
    assert 'a.txt: la plataforma (BMC) falló al adjuntarlo' in writer.batch_notes[-1]
    assert writer.notes == []  # nothing left to say in a separate note
    assert result.success is False


async def test_skipped_and_failed_files_are_listed_together_in_one_note_when_the_only_note_fails(base: Path) -> None:
    stage(base, {'a.txt': b'x', 'virus.exe': b'x'})
    writer = FakeWriter(failures={'a.txt': BaseOutput(success=False, message='Error: BMC')})

    result = await make(base, writer, allowed=frozenset({'txt'})).attach(STAGING_ID)

    assert writer.batches == []
    assert len(writer.notes) == 1
    assert 'virus.exe: extensión no permitida (.exe)' in writer.notes[0]
    assert 'a.txt: la plataforma (BMC) falló al adjuntarlo' in writer.notes[0]
    assert result.success is False


async def test_write_disabled_stops_the_run(base: Path) -> None:
    stage(base, {'a.txt': b'x', 'b.txt': b'x'})
    disabled = BaseOutput(success=False, message=USER_ERROR_MESSAGE_WRITE_DISABLED)
    writer = FakeWriter(failures={'a.txt': disabled})

    result = await make(base, writer).attach(STAGING_ID)

    assert result.success is False
    assert result.message == USER_ERROR_MESSAGE_WRITE_DISABLED
    assert writer.batches == []
    assert writer.notes == []


async def test_empty_manifest_is_success_and_creates_no_note(base: Path) -> None:
    stage(base, {}, manifest={'files': []})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert result.success is True
    assert report(result)['attached'] == []
    assert writer.notes == []


async def test_file_with_a_disallowed_extension_is_skipped_and_noted(base: Path) -> None:
    stage(base, {'correo_original.eml': b'e', 'foto.png': b'p', 'virus.exe': b'x', 'sin_extension': b'x'})
    writer = FakeWriter()

    result = await make(base, writer, allowed=frozenset({'png'})).attach(STAGING_ID)

    assert writer.shown == ['mensajeOriginal.eml', 'adjunto_1.png']
    skipped = {(item['name'], item['reason']) for item in report(result)['skipped']}
    assert skipped == {('virus.exe', 'invalid_type'), ('sin_extension', 'invalid_type')}
    assert 'virus.exe: extensión no permitida (.exe)' in writer.batch_notes[0]
    assert 'sin_extension: no tiene extensión' in writer.batch_notes[0]
    assert result.success is True


async def test_files_the_sender_discarded_are_listed_in_the_note_with_its_reason(base: Path) -> None:
    stage(base, {'correo_original.eml': b'e', 'foto.png': b'p'})
    manifest = json.loads((base / STAGING_ID / 'manifest.json').read_text(encoding='utf-8'))
    manifest['discarded'] = [
        {'name': 'LEEME.md', 'reason': 'extensión no permitida (.md)'},
        {'name': 'OneDrive_1.zip', 'reason': 'extensión no permitida (.zip)'},
    ]
    (base / STAGING_ID / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.shown == ['mensajeOriginal.eml', 'adjunto_1.png']
    note = writer.batch_notes[0]
    assert 'LEEME.md: extensión no permitida (.md)' in note
    assert 'OneDrive_1.zip: extensión no permitida (.zip)' in note
    assert writer.notes == []
    skipped = {(item['name'], item['reason']) for item in report(result)['skipped']}
    assert skipped == {('LEEME.md', 'discarded'), ('OneDrive_1.zip', 'discarded')}
    assert result.success is True


async def test_discarded_files_alone_get_a_note_without_attachments(base: Path) -> None:
    stage(base, {}, manifest={'files': [], 'discarded': [{'name': 'a.zip', 'reason': 'extensión no permitida (.zip)'}]})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert writer.batches == []
    assert writer.notes == ['No se adjuntaron estos archivos del correo:\n- a.zip: extensión no permitida (.zip)']
    assert result.success is True


@pytest.mark.parametrize(
    'discarded',
    ['no es lista', [None, 7, 'x'], [{'reason': 'sin nombre'}], [{'name': '', 'reason': 'vacío'}], [{'name': 5}]],
)
async def test_malformed_discarded_is_ignored_without_failing(base: Path, discarded: object) -> None:
    stage(base, {'a.txt': b'x'}, manifest={'files': [{'name': 'a.txt'}], 'discarded': discarded})
    writer = FakeWriter()

    result = await make(base, writer).attach(STAGING_ID)

    assert result.success is True
    assert writer.shown == ['adjunto_1.txt']
    assert 'No se adjuntaron' not in writer.batch_notes[0]


async def test_discarded_text_is_cleaned_and_capped(base: Path) -> None:
    long_reason = 'motivo ' * 60
    messy = f'  línea uno\n\nlínea dos {long_reason}'
    discarded = [{'name': 'raro\nnombre.md', 'reason': messy}, {'name': 'sin motivo.md'}]
    stage(base, {'a.txt': b'x'}, manifest={'files': [{'name': 'a.txt'}], 'discarded': discarded})
    writer = FakeWriter()

    await make(base, writer).attach(STAGING_ID)

    lines = [line for line in writer.batch_notes[0].split('\n') if line.startswith('- ') and '.md' in line]
    assert len(lines) == len(discarded)
    assert lines[0].startswith('- raro nombre.md: línea uno línea dos motivo')
    assert len(lines[0]) <= MAX_DISCARDED_LINE
    assert lines[1] == '- sin motivo.md: no se adjuntó (el servicio que preparó los archivos lo descartó)'
