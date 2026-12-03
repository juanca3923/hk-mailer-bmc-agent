"""Pure reading of the ``discarded`` list the mailer writes in a staging manifest."""

from __future__ import annotations

from constants.bmc.staged import DISCARDED_WITHOUT_REASON, MAX_DISCARDED_NAME_CHARS, MAX_DISCARDED_REASON_CHARS


def _one_line(text: str, limit: int) -> str:
    """Collapse every run of whitespace (newlines included) into one space and cap the length."""
    cleaned = ' '.join(text.split())
    return cleaned if len(cleaned) <= limit else f'{cleaned[: limit - 1].rstrip()}…'


def parse_discarded(raw: object) -> list[tuple[str, str]]:
    """Return ``(name, reason)`` of the files the sender left out, ready to show in the ticket note.

    Anything that is not a list of ``{"name", "reason"}`` objects is ignored: the list is optional and must
    never make an upload fail. Names and reasons are cleaned to one line and capped.

    Parameters
    ----------
    raw : object
        Value of the manifest's ``discarded`` key.

    Returns
    -------
    list[tuple[str, str]]
        One pair per well-formed item; a missing reason becomes a generic one.
    """
    if not isinstance(raw, list):
        return []
    discarded: list[tuple[str, str]] = []
    for item in raw:
        name = item.get('name') if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip():
            continue
        reason = item.get('reason')
        text = _one_line(reason, MAX_DISCARDED_REASON_CHARS) if isinstance(reason, str) else ''
        discarded.append((_one_line(name, MAX_DISCARDED_NAME_CHARS), text or DISCARDED_WITHOUT_REASON))
    return discarded
