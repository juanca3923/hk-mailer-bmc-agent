"""Constantes de configuración: patrones, límites y niveles de log."""

from __future__ import annotations

import logging
import re

AGENT_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]*\Z")


# Logical file name without extension: leading letter/digit, rest alphanumeric + _ -
SKILL_STEM_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}$")


# Cap on the characters returned to the LLM when reading a whole guide
DEFAULT_MAX_SKILL_CHARS = 12_000


LEVELS = {
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
}
