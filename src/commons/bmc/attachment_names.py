"""Pure naming of the files a ticket shows: the original email and numbered attachments."""

from __future__ import annotations

from collections.abc import Sequence

from constants.bmc.staged import ATTACHMENT_DISPLAY_PREFIX, ORIGINAL_EMAIL_DISPLAY_NAME, STAGED_ORIGINAL_EMAIL_NAME


def _extension(file_name: str) -> str:
    """Return the lowercase text after the last dot, with its dot (empty when there is none)."""
    stem, dot, extension = file_name.strip().rpartition('.')
    return f'.{extension.lower()}' if dot and stem and extension else ''


def final_names(file_names: Sequence[str]) -> list[str]:
    """Return the name each uploaded file shows in the ticket, in the same order.

    The original email the mailer stages becomes ``mensajeOriginal.eml``; every other file becomes
    ``adjunto_<n>.<extension>``, numbered from 1 in the order given (the original file name is not kept).

    Parameters
    ----------
    file_names : Sequence[str]
        Names of the files that will be uploaded, as they are in the shared folder.

    Returns
    -------
    list[str]
        One final name per input name.
    """
    names: list[str] = []
    counter = 0
    for file_name in file_names:
        if file_name == STAGED_ORIGINAL_EMAIL_NAME:
            names.append(ORIGINAL_EMAIL_DISPLAY_NAME)
            continue
        counter += 1
        names.append(f'{ATTACHMENT_DISPLAY_PREFIX}{counter}{_extension(file_name)}')
    return names
