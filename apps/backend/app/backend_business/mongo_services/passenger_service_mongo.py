from __future__ import annotations

from typing import Any

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.passenger_repository_mongo import (
    MongoPassengerRepository,
)


class MongoPassengerService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.repo = MongoPassengerRepository(self.db)

    def find_by_passport(self, passport_number: str) -> dict[str, Any] | None:
        return self.repo.find_by_passport(passport_number)

    def create_or_get_passenger(
        self,
        *,
        passport_number: str,
        full_name: str,
        email: str | None,
    ) -> tuple[dict[str, Any], bool]:
        existing = self.repo.find_by_passport(passport_number)
        if existing is not None:
            return existing, False

        created = self.repo.create_passenger(
            passport_number=passport_number,
            full_name=full_name,
            email=email,
        )
        return created, True