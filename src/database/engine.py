"""Database engine."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from database.config import DatabaseConfig
from database.models import Base

engine = create_async_engine(
    DatabaseConfig.url(),
    echo=DatabaseConfig.echo(),
    pool_pre_ping=True,
)

ASYNCSESSIONLOCAL = async_sessionmaker[AsyncSession](bind=engine, expire_on_commit=False)


@asynccontextmanager
async def get_session() -> AsyncIterator[AsyncSession]:
    """Get a database session."""
    async with ASYNCSESSIONLOCAL() as session:
        yield session


async def close_engine() -> None:
    """Close the database engine."""
    await engine.dispose()


async def ensure_schema() -> None:
    """Create the schema if it does not exist (useful in dev and as a fallback)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
