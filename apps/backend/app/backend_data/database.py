"""Fábricas de sesión PostgreSQL y cliente MongoDB."""

from __future__ import annotations

from functools import lru_cache

from pymongo import MongoClient
from pymongo.database import Database
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.settings import get_config


@lru_cache
def get_session_factory():
    cfg = get_config()
    if not cfg.postgres_url:
        return None
    engine = create_engine(cfg.postgres_url, pool_pre_ping=True)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


def clear_db_cache() -> None:
    get_session_factory.cache_clear()
    mongo_client.cache_clear()


@lru_cache
def mongo_client() -> MongoClient:
    return MongoClient(get_config().mongodb_url)


def get_mongo_db() -> Database:
    return mongo_client()[get_config().mongodb_db_name]
