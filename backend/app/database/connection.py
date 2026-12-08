"""Async SQLAlchemy engine, session factory and schema bootstrap."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from backend.app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_engine_kwargs: dict = {"echo": False}
if settings.is_sqlite:
    from sqlalchemy.pool import NullPool

    # SQLite connections are cheap; not pooling them keeps them off any one event loop.
    _engine_kwargs["poolclass"] = NullPool
    # Make sure the folder for a file-based SQLite database exists.
    db_path = settings.DATABASE_URL.split("///", 1)[-1]
    if db_path and db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
else:
    _engine_kwargs.update(pool_size=10, max_overflow=10, pool_pre_ping=True, pool_recycle=300)

async_engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

async_session_factory = async_sessionmaker(
    bind=async_engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yield a session, commit on success, roll back on error."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Create the pgvector extension (on PostgreSQL) and all tables."""
    from backend.app.database import models  # noqa: F401  (registers the models)

    async with async_engine.begin() as conn:
        if not settings.is_sqlite:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema ready")
