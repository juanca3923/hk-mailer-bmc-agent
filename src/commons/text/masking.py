"""Pure helpers that hide personal data before it is written to logs or returned to another service."""

from __future__ import annotations

import re
from collections.abc import Iterable

from constants.bmc.tickets import TICKET_NUMBER_PATTERN
from constants.text.masking import (
    EMAIL_PATTERN,
    EMAIL_PLACEHOLDER,
    MASKED_VALUE,
    MIN_MASKED_NAME_CHARS,
    NAME_PLACEHOLDER,
    PHONE_PATTERN,
    PHONE_PLACEHOLDER,
    TICKET_NUMBER_VISIBLE_DIGITS,
    TRUNCATION_MARK,
)


def mask_email(address: str) -> str:
    """Mask the local part of an email address, keeping its first character and domain.

    Parameters
    ----------
    address : str
        Email address (``user@domain``); surrounding whitespace is ignored.

    Returns
    -------
    str
        ``u***@domain``; ``***`` when the value does not look like an address.
    """
    local, separator, domain = address.strip().partition('@')
    if not separator or not local or not domain:
        return MASKED_VALUE
    return f'{local[0]}***@{domain}'


def mask_ticket_number(number: str) -> str:
    """Mask a ticket number for logs, keeping its prefix and last digits.

    Parameters
    ----------
    number : str
        Ticket number such as ``INC000000012345`` or ``WO0000000099``.

    Returns
    -------
    str
        ``INC***2345``; ``***`` when the value is not a ticket number.
    """
    match = TICKET_NUMBER_PATTERN.match(number.strip().upper())
    if match is None:
        return MASKED_VALUE
    visible = match.group('digits')[-TICKET_NUMBER_VISIBLE_DIGITS:]
    return f'{match.group("prefix")}***{visible}'


def mask_contact_data(text: str) -> str:
    """Replace the emails and phone numbers found in free text.

    Parameters
    ----------
    text : str
        Free text, e.g. the body of a ticket note.

    Returns
    -------
    str
        The text with each email and phone number replaced by a placeholder; ticket numbers and short
        numbers are kept.
    """
    without_emails = EMAIL_PATTERN.sub(EMAIL_PLACEHOLDER, text)
    return PHONE_PATTERN.sub(PHONE_PLACEHOLDER, without_emails)


def mask_names(text: str, names: Iterable[str]) -> str:
    """Replace every known name word found in free text, ignoring case.

    Only whole words are replaced (``Juan`` does not hide part of ``Juanita``), and words shorter than
    ``MIN_MASKED_NAME_CHARS`` are skipped. This hides names the caller already knows; it cannot detect
    an unknown name written in free text.

    Parameters
    ----------
    text : str
        Free text, e.g. the body of a ticket note.
    names : Iterable[str]
        Full names, logins or any text whose words must not appear (each word is masked on its own).

    Returns
    -------
    str
        The text with each known name word replaced by a placeholder.
    """
    words = {word for name in names for word in re.split(r'\W+', name) if len(word) >= MIN_MASKED_NAME_CHARS}
    if not words:
        return text
    alternatives = '|'.join(re.escape(word) for word in sorted(words, key=len, reverse=True))
    pattern = re.compile(rf'(?<!\w)(?:{alternatives})(?!\w)', re.IGNORECASE)
    return pattern.sub(NAME_PLACEHOLDER, text)


def collapse_to_line(text: str, max_chars: int) -> str:
    """Join the lines of a text into one and cut it to a maximum length.

    Parameters
    ----------
    text : str
        Text that may span several lines.
    max_chars : int
        Maximum length of the result, truncation mark included.

    Returns
    -------
    str
        The text on one line, ending with ``…`` when it was cut.
    """
    line = ' '.join(text.split())
    if len(line) <= max_chars:
        return line
    return line[: max_chars - len(TRUNCATION_MARK)] + TRUNCATION_MARK
