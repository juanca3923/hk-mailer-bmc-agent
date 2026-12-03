"""Configuración de AgentForge."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal, Self

from dotenv import load_dotenv
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from constants.config import AGENT_SLUG_RE

logger = logging.getLogger(__name__)


def system_prompt_path() -> Path:
    """Default path to the main prompt at the repo root (`system.promt.md`)."""
    return Settings.repo_root() / "system.promt.md"


def skills_dir() -> Path:
    """Fixed directory of Markdown guides/skills at the repo root (`skills/`)."""
    return Settings.repo_root() / "skills"


class Settings(BaseSettings):
    """Configuración de AgentForge."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    ollama_base_url: str = Field(default="", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="", alias="OLLAMA_MODEL")

    llm_provider: Literal["ollama", "openai", "anthropic", "huggingface"] = Field(
        alias="LLM_PROVIDER",
    )
    # Sampling temperature shared by the 4 providers. It used to be a fixed 0.6 in
    # `build_llm`; it is exposed as optional with that same default value.
    llm_temperature: float = Field(default=0.6, alias="LLM_TEMPERATURE")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="", alias="OPENAI_MODEL")
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="", alias="ANTHROPIC_MODEL")
    huggingface_api_key: str = Field(default="", alias="HUGGINGFACE_API_KEY")
    huggingface_model: str = Field(default="", alias="HUGGINGFACE_MODEL")
    # Inference provider behind the HF Inference Providers router (e.g. "together",
    # "novita", "cerebras"). Empty -> "auto" (HF picks the first one available for the model).
    huggingface_provider: str = Field(default="", alias="HUGGINGFACE_PROVIDER")
    # Name of the HF organization to bill inference usage to
    # (equivalent to InferenceClient(bill_to=...)). Empty -> billed to the token's account.
    huggingface_bill_to: str = Field(default="", alias="HUGGINGFACE_BILL_TO")
    # Output token limit for the HF endpoint. It used to be a fixed 2048 in
    # `get_huggingface_llm`; it is exposed as optional with that same default value.
    huggingface_max_new_tokens: int = Field(default=2048, alias="HUGGINGFACE_MAX_NEW_TOKENS")
    # ONLY for corporate networks with TLS inspection whose root CA uses a weak RSA key
    # (<2048 bits) or a SHA-1 signature: relaxes OpenSSL's security level (SECLEVEL=1) for
    # the huggingface_hub HTTP client. Certificate verification stays on (it is not
    # the same as verify=False); only an already obsolete algorithm/key size is accepted.
    # It also requires `SSL_CERT_FILE` pointing to a bundle that includes that corporate CA.
    # NEVER enable in production: the right fix is to reissue the CA with a key >= 2048.
    huggingface_allow_legacy_tls: bool = Field(default=False, alias="HUGGINGFACE_ALLOW_LEGACY_TLS")

    langfuse_public_key: str = Field(default="", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field(default="", alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field(default="", alias="LANGFUSE_HOST")
    langfuse_prompt_name: str = Field(default="", alias="LANGFUSE_PROMPT_NAME")
    langfuse_prompt_label: str = Field(default="latest", alias="LANGFUSE_PROMPT_LABEL")
    langfuse_ssl_verify: bool = Field(default=True, alias="LANGFUSE_SSL_VERIFY")

    # Lista separada por comas. Ej: "http://localhost:8001/mcp,http://localhost:9000/mcp"
    mcp_urls: str = Field(default="", alias="MCP_URLS")

    stream: bool = Field(default=False, alias="STREAM")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # Caps per run (0 = no cap): they stop a model that repeats tools or loops.
    agent_max_model_calls_per_run: int = Field(default=20, ge=0, alias="AGENT_MAX_MODEL_CALLS_PER_RUN")
    agent_max_tool_calls_per_run: int = Field(default=15, ge=0, alias="AGENT_MAX_TOOL_CALLS_PER_RUN")
    bmc_max_create_calls_per_run: int = Field(default=3, ge=0, alias="BMC_MAX_CREATE_CALLS_PER_RUN")

    http_host: str = Field(default="0.0.0.0", alias="HTTP_HOST")
    http_port: int = Field(alias="HTTP_PORT")

    # CORS: comma-separated list or "*" to allow any origin.
    # If ``cors_allow_credentials`` is True, do not use "*" (browsers reject it).
    cors_origins: str = Field(default="*", alias="CORS_ORIGINS")
    cors_allow_credentials: bool = Field(default=False, alias="CORS_ALLOW_CREDENTIALS")

    # If True (default): concurrent turns are allowed in POST /chat,
    # POST /chat/stream and A2A (each chat is already isolated by its own UUID/thread_id in
    # the checkpointer, so running them in parallel does not mix state between chats). If
    # False: one run per turn — a new turn is rejected with 409 while one is in
    # progress.
    http_allow_concurrent_turns: bool = Field(default=True, alias="HTTP_ALLOW_CONCURRENT_TURNS")

    # Instance identifier (DB, logs, default A2A). Pattern: ^[a-z][a-z0-9_]*$
    agent_slug: str = Field(default="agent_forge", alias="AGENT_SLUG")
    # Display name (Agent Card). Empty → title derived from the slug.
    agent_display_name: str = Field(default="Agente BMC Helix", alias="AGENT_DISPLAY_NAME")
    # Short description of the A2A Agent Card (per instance / deployment).
    agent_card_description: str = Field(default="", alias="AGENT_CARD_DESCRIPTION")

    # Full text of the system prompt. If not empty, it takes priority over the file.
    system_prompt_env: str = Field(default="", alias="SYSTEM_PROMPT")
    # Path to the main prompt file (absolute or relative to the repo root).
    system_prompt_path_env: str = Field(default="", alias="SYSTEM_PROMPT_PATH")

    # Empty → ``agent_slug`` is used as the local A2A ``assistant_id``.
    a2a_assistant_id: str = Field(default="", alias="A2A_ASSISTANT_ID")
    a2a_protocol_version: str = Field(default="0.2.6", alias="A2A_PROTOCOL_VERSION")
    # A2A peers (outbound): comma-separated. Each entry MUST be the remote peer's ``base_url|assistant_id``.
    a2a_peer_urls: str = Field(default="", alias="A2A_PEER_URLS")

    # Postgres (audit/logs of the agent's runs)
    database_url: str = Field(alias="DATABASE_URL")
    db_echo: bool = Field(default=False, alias="DB_ECHO")

    # IANA time zone used by the `get_current_date` tool (``zoneinfo`` name,
    # e.g. "America/Bogota"). Colombia by default; independent of the container OS's TZ.
    agent_timezone: str = Field(default="America/Bogota", alias="AGENT_TIMEZONE")

    @field_validator("llm_provider", mode="before")
    @classmethod
    def normalize_llm_provider(cls, value: object) -> str:
        raw = (str(value).strip().lower() if value is not None else "") or "ollama"
        if raw not in ("ollama", "openai", "anthropic", "huggingface"):
            msg = "LLM_PROVIDER debe ser uno de: ollama, openai, anthropic, huggingface"
            raise ValueError(msg)
        return raw

    @field_validator("agent_slug")
    @classmethod
    def validate_agent_slug(cls, value: str) -> str:
        slug = (value or "").strip()
        if not AGENT_SLUG_RE.match(slug):
            msg = (
                "AGENT_SLUG debe coincidir con ^[a-z][a-z0-9_]*$ "
                "(minúscula inicial, luego letras minúsculas, dígitos o _)"
            )
            raise ValueError(msg)
        return slug

    @model_validator(mode="after")
    def validate_provider_keys_and_langfuse(self) -> Self:
        self._validate_provider_required_keys()
        self._validate_langfuse_prompt_required_keys()
        return self

    def _required_fields_for_provider(self) -> list[tuple[str, str]]:
        """Required fields (value, environment variable name) for ``llm_provider``.

        Returns
        -------
        list[tuple[str, str]]
            ``(value, ENV_VAR)`` pairs in the order they must be validated; empty if the
            active provider has no additional fields to validate here.
        """
        by_provider: dict[str, list[tuple[str, str]]] = {
            "ollama": [(self.ollama_model, "OLLAMA_MODEL")],
            "openai": [(self.openai_api_key, "OPENAI_API_KEY")],
            "anthropic": [(self.anthropic_api_key, "ANTHROPIC_API_KEY")],
            "huggingface": [
                (self.huggingface_api_key, "HUGGINGFACE_API_KEY"),
                (self.huggingface_model, "HUGGINGFACE_MODEL"),
            ],
        }
        return by_provider.get(self.llm_provider, [])

    def _validate_provider_required_keys(self) -> None:
        """Lanza ``ValueError`` si falta algún campo obligatorio del ``llm_provider`` activo."""
        for value, env_name in self._required_fields_for_provider():
            if not (value or "").strip():
                msg = f"{env_name} es obligatorio cuando LLM_PROVIDER={self.llm_provider}"
                raise ValueError(msg)

    @staticmethod
    def repo_root() -> Path:
        """Raíz del repositorio (directorio que contiene ``system.promt.md`` y ``skills/``)."""
        return Path(__file__).resolve().parents[2]

    @classmethod
    def load(cls) -> "Settings":
        """Carga la configuración desde el archivo .env."""
        load_dotenv(override=False)
        return cls()

    @property
    def effective_a2a_assistant_id(self) -> str:
        """``A2A_ASSISTANT_ID`` explícito, o ``agent_slug`` si no se definió."""
        explicit = (self.a2a_assistant_id or "").strip()
        return explicit if explicit else self.agent_slug

    @property
    def effective_agent_display_name(self) -> str:
        """Agent Card name; by default a readable title derived from the slug."""
        name = (self.agent_display_name or "").strip()
        if name:
            return name
        return str(self.agent_slug).replace("_", " ").title()

    @property
    def effective_agent_card_description(self) -> str:
        """Agent Card ``description`` text; by default a generic message plus the slug."""
        text = (self.agent_card_description or "").strip()
        if text:
            return text
        return (
            "Agente que registra y consulta incidentes y órdenes de trabajo en BMC Helix ARUS. "
            "Crea el ticket a nombre de quien envió el correo: requiere su correo real (nunca inventado) y la "
            "descripción del caso (si es para otra persona, va en la descripción). Los tickets se crean y quedan "
            "abiertos; solo cierra un ticket («Acción: cerrar») o le agrega una nota («Acción: nota») cuando el "
            "mensaje lo pide de forma explícita con el número del ticket. Para consultar un ticket requiere su "
            "número (INC... o WO...) o el correo del solicitante. "
            f"Instancia: {self.agent_slug}."
        )

    @property
    def langfuse_tracing_ready(self) -> bool:
        """True if there are enough credentials for the Langfuse tracing callback."""
        return bool(
            (self.langfuse_public_key or "").strip()
            and (self.langfuse_secret_key or "").strip()
            and (self.langfuse_host or "").strip()
        )

    @property
    def asyncpg_url(self) -> str:
        """Connection URL in asyncpg's native format (without SQLAlchemy's +asyncpg prefix).

        asyncpg.create_pool() expects 'postgresql://...' instead of 'postgresql+asyncpg://...'.
        """
        return str(self.database_url).replace("postgresql+asyncpg://", "postgresql://", 1)

    @staticmethod
    def get_value_or_empty(value: str | None) -> str:
        """Get the value of a string and turn it into an empty string if it is None."""
        return (value or "").strip()

    def _validate_langfuse_prompt_required_keys(self) -> None:
        name = self.get_value_or_empty(self.langfuse_prompt_name)
        if name:
            missing: list[str] = []
            if not self.get_value_or_empty(self.langfuse_public_key):
                missing.append("LANGFUSE_PUBLIC_KEY")
            if not self.get_value_or_empty(self.langfuse_secret_key):
                missing.append("LANGFUSE_SECRET_KEY")
            if not self.get_value_or_empty(self.langfuse_host):
                missing.append("LANGFUSE_HOST")
            if not self.get_value_or_empty(self.langfuse_prompt_label):
                missing.append("LANGFUSE_PROMPT_LABEL")
            if missing:
                msg = "Si LANGFUSE_PROMPT_NAME está definido, deben configurarse: " + ", ".join(missing)
                raise ValueError(msg)

    def resolved_system_prompt_file(self) -> Path:
        """Archivo principal del system prompt cuando no se usa ``SYSTEM_PROMPT``."""
        raw = (self.system_prompt_path_env or "").strip()
        if raw:
            path = Path(raw)
            if not path.is_absolute():
                path = self.repo_root() / path
            return path
        return self.repo_root() / "system.promt.md"

    def normalized_cors_origins(self) -> list[str]:
        """Orígenes permitidos para CORSMiddleware (coma‑separados o ``*``)."""
        raw = (self.cors_origins or "").strip()
        if not raw or raw == "*":
            return ["*"]
        parts = [part.strip() for part in raw.split(",") if part.strip()]
        return parts if parts else ["*"]

    def normalized_mcp_urls(self) -> list[str]:
        """Normaliza las URLs MCP separadas por comas."""
        urls = [mcp.strip() for mcp in str(self.mcp_urls).split(",") if mcp.strip()]
        return list(dict.fromkeys(urls))

    def normalized_a2a_peer_configs(self) -> list[tuple[str, str]]:
        """(base_url, assistant_id) pairs for every remote A2A peer.

        Each (comma-separated) segment in ``a2a_peer_urls`` must be exactly
        ``base_url|assistant_id`` with both parts non-empty after ``strip``.
        Any other format is skipped (not made available for use) and a WARNING is logged.
        """
        seen: dict[tuple[str, str], None] = {}
        out: list[tuple[str, str]] = []
        for position, raw in enumerate(str(self.a2a_peer_urls).split(","), start=1):
            segment = raw.strip()
            if not segment:
                continue
            if "|" not in segment:
                logger.warning(
                    "A2A_PEER_URLS: entrada #%d omitida (se requiere formato 'url|agent_id')",
                    position,
                )
                continue
            base_part, aid_part = segment.split("|", 1)
            base_url = base_part.strip().rstrip("/")
            peer_aid = aid_part.strip()
            if not base_url or not peer_aid:
                logger.warning(
                    "A2A_PEER_URLS: entrada #%d omitida (url y agent_id no vacíos)",
                    position,
                )
                continue
            key = (base_url, peer_aid)
            if key not in seen:
                seen[key] = None
                out.append(key)
        return out
