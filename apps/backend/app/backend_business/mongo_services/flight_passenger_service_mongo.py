from __future__ import annotations

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.flight_passenger_repository_mongo import (
    MongoFlightPassengerRepository,
)


class MongoFlightPassengerService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.repo = MongoFlightPassengerRepository(self.db)

    def list_passengers_for_flight(self, flight_id: str) -> list[dict]:
        reservations = self.repo.get_reservations_by_flight(flight_id)
        tickets = self.repo.get_tickets_by_flight(flight_id)

        passenger_ids = []
        seen = set()

        for row in reservations + tickets:
            pid = row.get("passengerId")
            if pid and pid not in seen:
                seen.add(pid)
                passenger_ids.append(pid)

        return self.repo.get_passengers_by_ids(passenger_ids)
#heriberto vargas