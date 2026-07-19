"""Async SQLAlchemy engine, session factory, and base model."""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


async def get_session() -> AsyncSession:  # type: ignore[misc]
    """FastAPI dependency that yields a database session."""
    async with async_session() as session:
        yield session


async def init_db() -> None:
    """Create all tables directly from the models, skipping Alembic.

    For tests and throwaway databases only. The application itself migrates with
    ``alembic upgrade head``; this cannot ALTER existing tables, so running it
    against a database that is already populated will not apply schema changes.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
