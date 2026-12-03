"""Database configuration for the SQLAlchemy engine and Alembic."""

from __future__ import annotations

from functools import lru_cache

from config import Settings


@lru_cache(maxsize=1)
def _load_settings() -> Settings:
    """Load and cache the project configuration (module singleton)."""
    return Settings.load()


class DatabaseConfig:
    """Provide URLs and configuration flags of the database.

    Centralizes URL derivation (asyncpg for SQLAlchemy, psycopg for Alembic)
    so the rest of the project does not repeat the transformation logic.
    """

    @staticmethod
    def url() -> str:
        """URL de conexión async para SQLAlchemy (postgresql+asyncpg://)."""
        return _load_settings().database_url

    @staticmethod
    def url_sync() -> str:
        """Synchronous connection URL for Alembic (postgresql+psycopg://).

        Alembic uses a synchronous engine; the asyncpg driver is replaced by psycopg v3.
        """
        url = DatabaseConfig.url()
        if url.startswith("postgresql+asyncpg://"):
            return url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
        return url

    @staticmethod
    def echo() -> bool:
        """Return True if SQL echo is enabled (for debugging in development)."""
        return bool(_load_settings().db_echo)
