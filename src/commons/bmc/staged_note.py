"""Pure text of the single ticket note that lists the uploaded files and the ones that were not."""

from __future__ import annotations

from collections.abc import Sequence

_ATTACHED_HEADER = 'Archivos del correo adjuntos a este ticket:'
_SKIPPED_HEADER = 'No se adjuntaron estos archivos del correo:'


def format_note(attached: Sequence[tuple[str, str]], skipped: Sequence[tuple[str, str]]) -> str:
    """Return the note text: the files uploaded in it and, when any, the ones that were left out and why.

    Parameters
    ----------
    attached : Sequence[tuple[str, str]]
        ``(name shown in the ticket, description)`` of the files uploaded with this note.
    skipped : Sequence[tuple[str, str]]
        ``(original file name, reason)`` of the files that were not uploaded.

    Returns
    -------
    str
        Blocks separated by a blank line; only the blocks that have files.
    """
    blocks = []
    if attached:
        blocks.append('\n'.join([_ATTACHED_HEADER, *(f'- {name}: {description}' for name, description in attached)]))
    if skipped:
        blocks.append('\n'.join([_SKIPPED_HEADER, *(f'- {name}: {reason}' for name, reason in skipped)]))
    return '\n\n'.join(blocks)
