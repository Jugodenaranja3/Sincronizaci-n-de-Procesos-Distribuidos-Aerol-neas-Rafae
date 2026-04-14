from __future__ import annotations

from typing import Any

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.flight_repository_mongo import (
    MongoFlightRepository,
)


class MongoFlightService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.repo = MongoFlightRepository(self.db)

    def search_flights(
        self,
        *,
        origin: str | None = None,
        destination: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        return self.repo.search_flights(
            origin=origin,
            destination=destination,
            limit=limit,
        )

    def get_flight(self, flight_id: str) -> dict[str, Any] | None:
        return self.repo.get_flight(flight_id)

    def list_seats_for_flight(self, flight_id: str) -> list[dict[str, Any]]:
        return self.repo.list_seats_for_flight(flight_id)