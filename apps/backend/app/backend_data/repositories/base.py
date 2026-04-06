"""Repositorio base sobre sesión SQLAlchemy (extensible por P2)."""

from __future__ import annotations

from typing import TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.backend_data.models import Base

T = TypeVar("T", bound=Base)


class BaseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @property
    def session(self) -> Session:
        return self._session

    def get(self, model: type[T], entity_id: UUID) -> T | None:
        return self._session.get(model, entity_id)

    def list_all(self, model: type[T], *, limit: int = 500) -> list[T]:
        return list(self._session.scalars(select(model).limit(limit)).all())
