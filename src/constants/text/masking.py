"""Placeholders and patterns used to hide personal data in free text."""

from __future__ import annotations

import re
from typing import Final

EMAIL_PLACEHOLDER: Final[str] = '[correo]'


PHONE_PLACEHOLDER: Final[str] = '[teléfono]'


NAME_PLACEHOLDER: Final[str] = '[nombre]'


TRUNCATION_MARK: Final[str] = '…'


# A name word shorter than this is never masked: it would hide ordinary words ("de", "la", "mi").
MIN_MASKED_NAME_CHARS: Final[int] = 3


EMAIL_PATTERN: Final[re.Pattern[str]] = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')


# Seven or more digits, optionally with a leading ``+`` and spaces, dots, dashes or parentheses between them.
# A digit run glued to letters (``INC000000012345``) is a ticket number, not a phone.
PHONE_PATTERN: Final[re.Pattern[str]] = re.compile(r'(?<![\w])\+?\(?\d[\d\s().-]{5,}\d(?![\w])')


TICKET_NUMBER_VISIBLE_DIGITS: Final[int] = 4


MASKED_VALUE: Final[str] = '***'
