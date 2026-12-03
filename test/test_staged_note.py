"""Text of the single ticket note that lists the uploaded files and the ones that were not."""

from commons.bmc.staged_note import format_note


def test_lists_attached_files_with_their_description() -> None:
    text = format_note([('mensajeOriginal.eml', 'Correo original.'), ('adjunto_1.png', 'Captura del error.')], [])
    assert text == (
        'Archivos del correo adjuntos a este ticket:\n'
        '- mensajeOriginal.eml: Correo original.\n'
        '- adjunto_1.png: Captura del error.'
    )


def test_lists_skipped_files_with_the_reason() -> None:
    text = format_note([], [('virus.exe', 'extensión no permitida (.exe)')])
    assert text == 'No se adjuntaron estos archivos del correo:\n- virus.exe: extensión no permitida (.exe)'


def test_both_blocks_are_separated_by_a_blank_line() -> None:
    text = format_note([('adjunto_1.png', 'x')], [('a.zip', 'extensión no permitida (.zip)')])
    assert text.split('\n\n') == [
        'Archivos del correo adjuntos a este ticket:\n- adjunto_1.png: x',
        'No se adjuntaron estos archivos del correo:\n- a.zip: extensión no permitida (.zip)',
    ]
