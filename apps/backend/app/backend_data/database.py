"""Fábricas de sesión PostgreSQL y cliente MongoDB."""

from __future__ import annotations

from functools import lru_cache
from typing import Generator

from pymongo import MongoClient
from pymongo.database import Database
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from ..settings import get_config


@lru_cache
def get_session_factory():
    cfg = get_config()
    if not cfg.postgres_url:
        return None
    engine = create_engine(cfg.postgres_url, pool_pre_ping=True)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


def get_db_session() -> Generator[Session, None, None]:
    """
    FastAPI-compatible dependency generator.

    Yields a SQLAlchemy Session and ensures it is closed when the request
    completes.  Any uncommitted transaction is rolled back automatically on
    close (autocommit=False).

    Usage in FastAPI handlers::

        from ..backend_data.database import get_db_session

        @router.post("/...")
        def my_endpoint(session: Session = Depends(get_db_session)):
            ...
    """
    factory = get_session_factory()
    if factory is None:
        raise RuntimeError(
            "PostgreSQL is not configured for this node "
            "(NODE_ID may be NODE_3 which uses MongoDB, not PostgreSQL)"
        )
    session: Session = factory()
    try:
        yield session
    finally:
        session.close()


def get_optional_db_session() -> Generator[Session | None, None, None]:
    """
    FastAPI dependency that yields a SQLAlchemy Session when PostgreSQL is
    configured (NODE_1 / NODE_2) or None when it is not (NODE_3 / MongoDB only).

    Use this instead of get_db_session() in handlers that must work on all
    three nodes — typically the sync_runtime internal routes that NODE_3 must
    also serve.  Callers are responsible for falling back to the MongoDB path
    when the yielded value is None.
    """
    factory = get_session_factory()
    if factory is None:
        yield None
        return
    session: Session = factory()
    try:
        yield session
    finally:
        session.close()


def clear_db_cache() -> None:
    get_session_factory.cache_clear()
    mongo_client.cache_clear()


@lru_cache
def mongo_client() -> MongoClient:
    return MongoClient(get_config().mongodb_url)


def get_mongo_db() -> Database:
    return mongo_client()[get_config().mongodb_db_name]
