"""Attach to a BMC ticket the files another agent staged in the shared folder.

The producer (``hk-mailer-agent``) writes ``<attachment_base_dir>/<staging_id>/`` with the files and a
``manifest.json`` of the form ``{"files": [{"name": "...", "description": "..."}]}``. This agent only
receives the ``staging_id``: file bytes never travel through any LLM context.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from commons.bmc.attachment_extensions import is_extension_allowed
from commons.bmc.attachment_names import final_names
from commons.bmc.staged_note import format_note
from constants.bmc.messages import (
    USER_ERROR_MESSAGE_ATTACHMENT_NOT_CONFIGURED,
    USER_ERROR_MESSAGE_STAGING_INVALID_ID,
    USER_ERROR_MESSAGE_STAGING_INVALID_MANIFEST,
    USER_ERROR_MESSAGE_STAGING_NOT_FOUND,
    USER_ERROR_MESSAGE_WRITE_DISABLED,
)
from constants.bmc.staged import (
    BYTES_PER_KB,
    BYTES_PER_MB,
    MANIFEST_FILE_NAME,
    MAX_ATTACHMENTS_PER_NOTE,
    STAGING_ID_PATTERN,
)
from type_defs.enums.bmc import StagedSkipReason
from type_defs.models.bmc.outputs import BaseOutput
from type_defs.models.bmc.staged_outcome import StagedFile, StagedOutcome
from type_defs.ports.bmc import TicketWriter

logger = logging.getLogger(__name__)

def format_size(size: int) -> str:
    """Return a short human-readable size (``KB`` below 1 MB, ``MB`` above).

    Parameters
    ----------
    size : int
        Size in bytes.

    Returns
    -------
    str
        For example ``'512 KB'`` or ``'10.5 MB'``.
    """
    if size < BYTES_PER_MB:
        return f'{size / BYTES_PER_KB:.0f} KB'
    return f'{size / BYTES_PER_MB:.1f} MB'


def is_plain_file_name(name: str) -> bool:
    """Tell whether ``name`` is a bare file name (no directories, no hidden files).

    Parameters
    ----------
    name : str
        Candidate name taken from a manifest.

    Returns
    -------
    bool
        ``False`` for empty names, separators (``/`` or ``\\``), ``.``/``..`` and dotfiles.
    """
    forbidden_chars = ('/', '\\', '\x00')
    return bool(name) and not name.startswith('.') and not any(char in name for char in forbidden_chars)


class StagedFilesAttacher:
    """Upload every file of a staging folder to a ticket, skipping what cannot be attached.

    Attributes
    ----------
    _writer : TicketWriter
        Adapter bound to one ticket.
    _base_dir : Path | None
        Shared folder root (``BMC_ATTACHMENT_BASE_DIR``); ``None`` disables the feature.
    _max_bytes : int
        Largest file BMC accepts.
    _allowed_extensions : frozenset[str] | None
        Extensions that may be uploaded; ``None`` disables the filter.
    """

    def __init__(
        self,
        writer: TicketWriter,
        base_dir: Path | None,
        max_bytes: int,
        allowed_extensions: frozenset[str] | None = None,
    ) -> None:
        self._writer = writer
        self._base_dir = base_dir
        self._max_bytes = max_bytes
        self._allowed_extensions = allowed_extensions

    async def attach(self, staging_id: str) -> BaseOutput:
        """Attach the files listed in ``<base>/<staging_id>/manifest.json``, three per ticket note.

        Files that cannot be uploaded (type not allowed, too large, missing, invalid name) are not uploaded; the
        last note also lists each one with its reason. Every uploaded file is shown with a final name:
        ``mensajeOriginal.eml`` for the original email and ``adjunto_<n>.<extension>`` for the rest.

        Parameters
        ----------
        staging_id : str
            Folder name produced by the staging agent.

        Returns
        -------
        BaseOutput
            ``success=True`` with a JSON report (``attached``, ``skipped``, ``failed``) when nothing
            failed; ``success=False`` for an invalid request or when any upload failed.
        """
        opened = self._open_staging(staging_id)
        if isinstance(opened, BaseOutput):
            return opened
        folder, entries = opened
        outcome = StagedOutcome()
        eligible = self._classify(folder, entries, outcome)
        stop = await self._upload(folder, eligible, outcome)
        if stop is not None:
            return stop
        logger.info(
            'staged files %s: attached=%d skipped=%d failed=%d',
            staging_id,
            len(outcome.attached),
            len(outcome.skipped),
            len(outcome.failed),
        )
        report = {'attached': outcome.attached, 'skipped': outcome.skipped, 'failed': outcome.failed}
        return BaseOutput(success=not outcome.failed, message=json.dumps(report, ensure_ascii=False))

    def _open_staging(self, staging_id: str) -> tuple[Path, list[tuple[str, str]]] | BaseOutput:
        """Validate the request and read the manifest, or return the failure output."""
        failure: BaseOutput | None = None
        folder = Path()
        if self._base_dir is None:
            logger.warning('staged files rejected: BMC_ATTACHMENT_BASE_DIR is not configured')
            failure = BaseOutput(success=False, message=USER_ERROR_MESSAGE_ATTACHMENT_NOT_CONFIGURED)
        elif not STAGING_ID_PATTERN.fullmatch(staging_id):
            logger.warning('staged files rejected: staging_id has an invalid format (len=%d)', len(staging_id))
            failure = BaseOutput(success=False, message=USER_ERROR_MESSAGE_STAGING_INVALID_ID)
        else:
            folder = (self._base_dir / staging_id).resolve()
            if not folder.is_dir() or not folder.is_relative_to(self._base_dir.resolve()):
                logger.warning('staged files rejected: folder %s not found or outside the base dir', staging_id)
                failure = BaseOutput(success=False, message=USER_ERROR_MESSAGE_STAGING_NOT_FOUND)
        if failure is not None:
            return failure
        entries = self._read_manifest(folder)
        logger.debug('staged files %s: manifest entries=%s', staging_id, None if entries is None else len(entries))
        if entries is None:
            logger.warning('staged files rejected: manifest of %s is missing or invalid', staging_id)
            return BaseOutput(success=False, message=USER_ERROR_MESSAGE_STAGING_INVALID_MANIFEST)
        return folder, entries

    @staticmethod
    def _read_manifest(folder: Path) -> list[tuple[str, str]] | None:
        """Return ``(name, description)`` pairs, or ``None`` when the manifest is missing/invalid."""
        try:
            data = json.loads((folder / MANIFEST_FILE_NAME).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        files = data.get('files') if isinstance(data, dict) else None
        if not isinstance(files, list):
            return None
        entries: list[tuple[str, str]] = []
        for item in files:
            name = item.get('name') if isinstance(item, dict) else None
            if not isinstance(name, str) or not name:
                return None
            description = item.get('description')
            text = description.strip() if isinstance(description, str) else ''
            entries.append((name, text or name))
        return entries

    def _classify(
        self, folder: Path, entries: list[tuple[str, str]], outcome: StagedOutcome
    ) -> list[tuple[str, str]]:
        """Split the manifest: return the files that can be uploaded and record the others in ``outcome``."""
        eligible: list[tuple[str, str]] = []
        for name, description in entries:
            reason = self._skip_reason(folder, name, outcome)
            if reason is None:
                eligible.append((name, description))
                continue
            logger.info('staged file skipped: name=%s reason=%s size=%s', name, reason, outcome.sizes.get(name))
            detail = self._describe_reason(name, reason, outcome)
            outcome.skipped.append({'name': name, 'reason': reason, 'detail': detail})
        return eligible

    async def _upload(
        self, folder: Path, eligible: list[tuple[str, str]], outcome: StagedOutcome
    ) -> BaseOutput | None:
        """Upload the eligible files three per note; the last note also lists the skipped ones.

        Returns a ``BaseOutput`` only when the whole run must stop (writes are disabled).
        """
        shown = final_names([name for name, _ in eligible])
        files = [StagedFile(name, shown_name, text) for (name, text), shown_name in zip(eligible, shown, strict=True)]
        step = MAX_ATTACHMENTS_PER_NOTE
        batches = [files[start : start + step] for start in range(0, len(files), step)]
        skipped = [(item['name'], item['detail']) for item in outcome.skipped]
        last_note_posted = False
        for index, batch in enumerate(batches):
            is_last = index == len(batches) - 1
            result = await self._upload_batch(folder, batch, skipped if is_last else [])
            if result.success:
                outcome.attached.extend(file.shown_name for file in batch)
                last_note_posted = last_note_posted or is_last
            elif result.message == USER_ERROR_MESSAGE_WRITE_DISABLED:
                return result
            else:
                logger.warning('staged files upload failed: files=%d', len(batch))
                outcome.failed.extend({'name': file.name, 'message': result.message} for file in batch)
        if skipped and not last_note_posted:
            await self._note_skipped(skipped)
        return None

    async def _upload_batch(
        self, folder: Path, batch: list[StagedFile], skipped: list[tuple[str, str]]
    ) -> BaseOutput:
        """Upload up to three files in one ticket note whose text lists them (and the skipped ones, when given)."""
        note = format_note([(file.shown_name, file.description) for file in batch], skipped)
        paths = [(str(folder / file.name), file.shown_name) for file in batch]
        return await self._writer.attach_batch(paths, note)

    def _skip_reason(self, folder: Path, name: str, outcome: StagedOutcome) -> str | None:
        """Return why ``name`` must not be uploaded, or ``None`` when it can be."""
        reason: str | None = None
        path = folder / name
        if not is_plain_file_name(name):
            reason = StagedSkipReason.INVALID_NAME
        elif not is_extension_allowed(name, self._allowed_extensions):
            reason = StagedSkipReason.INVALID_TYPE
        elif path.is_symlink() or (path.exists() and not path.resolve().is_relative_to(folder)):
            reason = StagedSkipReason.NOT_ALLOWED
        elif not path.is_file():
            reason = StagedSkipReason.MISSING
        else:
            size = path.stat().st_size
            outcome.sizes[name] = size
            if size > self._max_bytes:
                reason = StagedSkipReason.TOO_LARGE
        return reason

    async def _note_skipped(self, skipped: list[tuple[str, str]]) -> None:
        """Leave one ticket note listing the files that could not be attached and why."""
        result = await self._writer.note(format_note([], skipped))
        if not result.success:
            logger.warning('No se pudo dejar la nota de adjuntos omitidos (%d archivos)', len(skipped))

    def _describe_reason(self, name: str, reason: str, outcome: StagedOutcome) -> str:
        """Human-readable (Spanish) reason shown in the ticket note for a file that was not attached."""
        if reason == StagedSkipReason.TOO_LARGE:
            size = format_size(outcome.sizes[name]) if name in outcome.sizes else 'tamaño desconocido'
            return f'supera el tamaño máximo permitido ({size}; máximo {format_size(self._max_bytes)})'
        if reason == StagedSkipReason.INVALID_TYPE:
            extension = name.rpartition('.')[2].lower() if '.' in name else ''
            if extension:
                return f'extensión no permitida (.{extension})'
            return 'no tiene extensión y no se puede validar su tipo'
        if reason == StagedSkipReason.INVALID_NAME:
            return 'el nombre del archivo no es válido'
        if reason == StagedSkipReason.NOT_ALLOWED:
            return 'ruta no permitida (enlace simbólico o fuera de la carpeta)'
        return 'no se encontró en la carpeta compartida'
