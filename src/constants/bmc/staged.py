"""Constantes de los archivos de adjuntos de la carpeta compartida."""

from __future__ import annotations

import re

STAGING_ID_PATTERN = re.compile(r'^[A-Za-z0-9_-]{8,64}$')


MANIFEST_FILE_NAME = 'manifest.json'


# Same default as the mailer's TICKET_FILES_ALLOWED_EXTENSIONS (the variable is shared by both agents).
DEFAULT_ALLOWED_EXTENSIONS = 'pdf,png,jpg,jpeg,gif,bmp,doc,docx,xls,xlsx,csv,txt'


# The original email the mailer always stages; it is not a user attachment, so it is never filtered.
ALWAYS_ALLOWED_EXTENSIONS = frozenset({'eml'})


# The mailer always names the original email this way; the ticket shows it as ``mensajeOriginal.eml``.
STAGED_ORIGINAL_EMAIL_NAME = 'correo_original.eml'


ORIGINAL_EMAIL_DISPLAY_NAME = 'mensajeOriginal.eml'


ATTACHMENT_DISPLAY_PREFIX = 'adjunto_'


# A work log entry (note) holds at most this many attachments (``WORK_LOG_ATTACHMENT_FIELDS``).
MAX_ATTACHMENTS_PER_NOTE = 3


# Limits for what the mailer writes in ``discarded`` (its ``reason`` already comes clean, at most 200 characters).
MAX_DISCARDED_NAME_CHARS = 150


MAX_DISCARDED_REASON_CHARS = 200


DISCARDED_WITHOUT_REASON = 'no se adjuntó (el servicio que preparó los archivos lo descartó)'


BYTES_PER_KB = 1024


BYTES_PER_MB = 1024 * 1024
