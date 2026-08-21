"""MARVIS Database Connection and Session Management"""
from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import settings
from backend.database.models import Base


# Synchronous engine and session
def get_sync_database_url() -> str:
    """Get synchronous database URL"""
    return settings.DATABASE_URL


engine = create_engine(
    get_sync_database_url(),
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_recycle=3600
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False
)


def init_database() -> None:
    """Initialize database - create all tables"""
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Get synchronous database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """Context manager for database session"""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Async support (for future use with FastAPI async endpoints)
def get_async_database_url() -> str:
    """Convert sync URL to async URL"""
    url = settings.DATABASE_URL
    if url.startswith("sqlite"):
        return url.replace("sqlite", "sqlite+aiosqlite")
    elif url.startswith("postgresql"):
        return url.replace("postgresql", "postgresql+asyncpg")
    return url


# Lazy initialization of async engine
_async_engine = None
_AsyncSessionLocal = None


def get_async_engine():
    """Get or create async engine"""
    global _async_engine
    if _async_engine is None:
        _async_engine = create_async_engine(
            get_async_database_url(),
            echo=settings.DEBUG,
            pool_pre_ping=True
        )
    return _async_engine


def get_async_session_maker():
    """Get or create async session maker"""
    global _AsyncSessionLocal
    if _AsyncSessionLocal is None:
        _AsyncSessionLocal = async_sessionmaker(
            bind=get_async_engine(),
            class_=AsyncSession,
            expire_on_commit=False
        )
    return _AsyncSessionLocal


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """Get async database session"""
    SessionMaker = get_async_session_maker()
    async with SessionMaker() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def get_async_db_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for async database session"""
    SessionMaker = get_async_session_maker()
    async with SessionMaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
