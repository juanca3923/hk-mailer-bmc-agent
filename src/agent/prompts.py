"""Load the agent prompt in two layers: system (golden rules) and base (behaviour)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from langfuse import Langfuse

from config import get_logger
from config.skill_catalog import build_skills_catalog_xml
from constants.agent import BASE_PROMPT_FILENAME, LANGFUSE_FETCH_TIMEOUT_S
from exception import AgentConfigError

if TYPE_CHECKING:
    from config.settings import Settings

logger = get_logger()


def load_system_prompt_for_settings(settings: "Settings") -> str:
    """Build the agent prompt in two layers, each with a single source.

    1. **system** (golden rules, fixed): ``SYSTEM_PROMPT`` (inline) or the file
       ``SYSTEM_PROMPT_PATH`` / ``system.promt.md``. Never from Langfuse.
    2. **base** (behaviour and guidance): the Langfuse prompt ``LANGFUSE_PROMPT_NAME`` if it exists and
       can be loaded; otherwise the local ``base.prompt.md``. The two are never used at the same time.

    The result is ``system`` + ``base`` + the ``<skills>`` catalog. If a layer is missing from all its
    sources, ``AgentConfigError`` is raised with the detail.
    """
    system_text = resolve_system_text(settings)
    base_text = resolve_base_text(settings)
    combined = f"{system_text.strip()}\n\n{base_text.strip()}"
    logger.info("system prompt: system=%d chars + base=%d chars", len(system_text.strip()), len(base_text.strip()))
    return finalize_system_prompt(combined)


def resolve_system_text(settings: "Settings") -> str:
    """Golden rules: ``SYSTEM_PROMPT`` (inline) or a local file; never Langfuse."""
    inline = (settings.system_prompt_env or "").strip()
    if inline:
        logger.info("system: origen=inline (%d chars)", len(inline))
        logger.debug("Texto del system prompt inline: %s", inline)
        return inline

    path = settings.resolved_system_prompt_file()
    if not path.exists():
        raise AgentConfigError(
            f"No se encontró el archivo de system prompt ({path}). "
            "Define SYSTEM_PROMPT o crea el archivo con las reglas de oro del agente."
        )
    text = read_required(path)
    logger.info("system: origen=archivo %s (%d chars)", path.name, len(text.strip()))
    logger.debug("Texto del system prompt: %s", text.strip())
    return text


def resolve_base_text(settings: "Settings") -> str:
    """Behaviour and guidance: Langfuse when available, otherwise the local ``base.prompt.md`` (never both)."""
    lf_name = (settings.langfuse_prompt_name or "").strip()
    if lf_name:
        fetched = fetch_prompt_from_langfuse(settings, lf_name).strip()
        if fetched:
            label = settings.langfuse_prompt_label
            logger.info("base: origen=langfuse name=%s label=%s (%d chars)", lf_name, label, len(fetched))
            logger.debug("Texto del base prompt de Langfuse: %s", fetched)
            return fetched
        logger.warning(
            "base: Langfuse no devolvió texto usable (name=%s); se usa el base local en su lugar", lf_name
        )

    base_path = settings.resolved_system_prompt_file().parent / BASE_PROMPT_FILENAME
    local = read_optional(base_path).strip()
    if not local:
        origin = f"Langfuse ({lf_name}) ni " if lf_name else ""
        raise AgentConfigError(
            f"No se pudo obtener el base prompt: ni {origin}el archivo local {base_path} tienen texto usable."
        )
    logger.info("base: origen=local %s (%d chars)", base_path.name, len(local))
    logger.debug("Texto del base prompt local: %s", local)
    return local


def fetch_prompt_from_langfuse(settings: "Settings", prompt_name: str) -> str:
    """Fetch the prompt text from Langfuse; empty string on failure."""
    try:
        client = Langfuse(
            public_key=settings.langfuse_public_key.strip(),
            secret_key=settings.langfuse_secret_key.strip(),
            host=settings.langfuse_host.strip(),
            timeout=LANGFUSE_FETCH_TIMEOUT_S,
        )
        logger.debug("Cargando prompt %s desde Langfuse con label %s", prompt_name, settings.langfuse_prompt_label)
        prompt = client.get_prompt(
            prompt_name,
            type="text",
            label=settings.langfuse_prompt_label,
            fetch_timeout_seconds=LANGFUSE_FETCH_TIMEOUT_S,
        )
        logger.info(
            "Langfuse prompt obtenido: name=%s label=%s version=%s",
            prompt_name,
            settings.langfuse_prompt_label,
            getattr(prompt, "version", None),
        )
        compiled = prompt.compile()
        if isinstance(compiled, str):
            return compiled
        return str(compiled)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:  # noqa: BLE001 — Langfuse SDK: get_prompt() documents that it propagates
        # any exception (no closed type); the recovery (log + "" -> fallback to the
        # local file) is the same whatever the type of failure. See "Excepciones anchas
        # justificadas" en .claude/rules/estandar-python.md.
        logger.warning(
            "No se pudo cargar el prompt desde Langfuse (name=%r): %s",
            prompt_name,
            type(exc).__name__,
        )
        return ""


def finalize_system_prompt(combined: str) -> str:
    """Append the ``<skills>`` block at the end when there are guides under ``skills/``."""
    skills_block = build_skills_catalog_xml()
    if not skills_block:
        return combined
    logger.debug("system prompt: catálogo skills inyectado (%d chars)", len(skills_block))
    return f"{combined.rstrip()}\n\n{skills_block}"


def read_required(path: Path) -> str:
    """Read a required file. Raises AgentConfigError when it is empty."""
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise AgentConfigError(f"El system prompt está vacío: {path}")
    return text


def read_optional(path: Path) -> str:
    """Read an optional file. Returns an empty string when it does not exist."""
    if not path.exists():
        logger.debug("fragmento de prompt no encontrado (opcional): %s", path)
        return ""
    text = path.read_text(encoding="utf-8")
    logger.debug("fragmento de prompt cargado: %s (%d chars)", path.name, len(text))
    return text
