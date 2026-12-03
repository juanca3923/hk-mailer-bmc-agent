"""Lifecycle management of the LangGraph checkpointer with Postgres."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from config import Settings, get_logger

logger = get_logger()


class CheckpointerManager:
    """Manage the lifecycle of AsyncPostgresSaver and its psycopg3 pool.

    Uses AsyncPostgresSaver.from_conn_string(), which internally creates and manages
    a connection pool with psycopg3. Designed to be used as a context manager
    from build_agent at agent startup.
    """

    @classmethod
    @asynccontextmanager
    async def build(cls, settings: Settings) -> AsyncIterator[AsyncPostgresSaver]:
        """Context manager that builds and hands over a ready-to-use AsyncPostgresSaver.

        Steps:
          1. Open the saver via from_conn_string (psycopg3 manages the pool internally).
          2. Call saver.setup() to create the checkpoint tables if they do not exist.
          3. Hand over the saver; on leaving the context psycopg3 closes the pool.

        Parameters
        ----------
        settings : Settings
            Project settings (needs asyncpg_url in postgresql:// format).
        """
        conn_string = settings.asyncpg_url
        logger.info("checkpointer: abriendo conexión psycopg3")
        # W0135 false positive: asynccontextmanager unwinds inner async-with on generator close.
        # pylint: disable=contextmanager-generator-missing-cleanup
        async with AsyncPostgresSaver.from_conn_string(conn_string) as saver:
            await saver.setup()
            logger.info("checkpointer: tablas de checkpoints listas (setup completado)")
            yield saver
        logger.info("checkpointer: conexión psycopg3 cerrada")
