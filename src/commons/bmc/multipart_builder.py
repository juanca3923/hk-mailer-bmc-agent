"""Build multipart form data for ``WOI:WorkInfo`` entries."""

import json
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel

from commons.bmc.entry_values_mapper import EntryValuesMapper
from constants.bmc.api import MULTIPART_ATTACH_PREFIX, MULTIPART_ENTRY_CONTENT_TYPE, MULTIPART_PART_ENTRY
from constants.bmc.fields import WORK_LOG_ATTACHMENT_FIELDS

# httpx ``files=`` mapping: field name -> (filename, content, content_type)
HttpxMultipartPart = tuple[str | None, bytes | str, str | None]
HttpxMultipartParts = dict[str, HttpxMultipartPart]


class WorkInfoMultipartBody:
    """Multipart payload for BMC ``WOI:WorkInfo`` POST.

    Always contains the ``entry`` form part (JSON ``values``). May also contain
    an ``attach-...`` part when a binary attachment is included. This is not a
    "file upload only" object: notes without attachment still use multipart.

    Attributes
    ----------
    parts : HttpxMultipartParts
        Internal part map passed to httpx at transport layer.
    """

    __slots__ = ("parts",)

    def __init__(self, parts: HttpxMultipartParts) -> None:
        self.parts = parts

    @property
    def has_binary_attachment(self) -> bool:
        """Whether a binary attach part is present in addition to ``entry``."""
        return len(self.parts) > 1

    def as_httpx_files(self) -> HttpxMultipartParts:
        """Return the part map for httpx ``files=`` (HTTP transport only).

        Returns
        -------
        HttpxMultipartParts
            Part name to (filename, content, content_type) tuples.
        """
        return self.parts


class AttachmentPart:
    """Binary attachment for work log multipart upload.

    Attributes
    ----------
    filename : str
        Name of the file on disk.
    content : bytes
        Raw file bytes.
    content_type : str
        MIME type for the attachment part.
    display_name : str
        Name BMC shows for the attachment (what the entry's attachment field holds); the file name when
        none is given.
    """

    def __init__(
        self,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
        display_name: str | None = None,
    ) -> None:
        self.filename = filename
        self.content = content
        self.content_type = content_type
        self.display_name = display_name or filename

    @classmethod
    def from_path(cls, path: Path) -> "AttachmentPart":
        """Load attachment bytes from a local file path.

        Parameters
        ----------
        path : Path
            Path to an existing file on disk.

        Returns
        -------
        AttachmentPart
            Part ready for ``MultipartBuilder.build``.

        Raises
        ------
        OSError
            If the file cannot be read.
        """
        data = path.read_bytes()
        return cls(filename=path.name, content=data)


class MultipartBuilder:
    """Construct multipart parts for BMC WorkInfo POST."""

    @staticmethod
    def build(
        values_model: BaseModel,
        attachments: Sequence[AttachmentPart] = (),
    ) -> WorkInfoMultipartBody:
        """Build multipart body for a WorkInfo create (note with optional attachments).

        BMC expects ``multipart/form-data`` with an ``entry`` part (JSON), even when
        there is no binary attachment. Each attachment goes in its own ``attach-...`` part and its visible
        name in the matching field of the entry (BMC shows that value as the file name).

        Parameters
        ----------
        values_model : BaseModel
            Work log values model (serialized as JSON in the ``entry`` part).
        attachments : Sequence[AttachmentPart], optional
            Up to three binary attachments, by default none.

        Returns
        -------
        WorkInfoMultipartBody
            Multipart payload with ``entry`` JSON and one attach part per attachment.

        Raises
        ------
        ValueError
            When more attachments than attachment fields are given.
        """
        if len(attachments) > len(WORK_LOG_ATTACHMENT_FIELDS):
            raise ValueError(f'A work log entry holds at most {len(WORK_LOG_ATTACHMENT_FIELDS)} attachments')
        values = EntryValuesMapper.to_values_dict(values_model)
        parts: HttpxMultipartParts = {}
        for field_name, attachment in zip(WORK_LOG_ATTACHMENT_FIELDS, attachments, strict=False):
            values[field_name] = attachment.display_name
            parts[f"{MULTIPART_ATTACH_PREFIX}{field_name}"] = (
                attachment.display_name,
                attachment.content,
                attachment.content_type,
            )
        entry_json = json.dumps({'values': values}, ensure_ascii=False)
        return WorkInfoMultipartBody(
            {MULTIPART_PART_ENTRY: (None, entry_json.encode("utf-8"), MULTIPART_ENTRY_CONTENT_TYPE), **parts},
        )
