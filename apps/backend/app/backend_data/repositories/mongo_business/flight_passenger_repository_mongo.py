from __future__ import annotations

from typing import Any

from pymongo.database import Database

from ...mongo_seed import COLL_PASSENGERS, COLL_RESERVATIONS, COLL_TICKETS


class MongoFlightPassengerRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_reservations_by_flight(self, flight_id: str) -> list[dict[str, Any]]:
        return list(self.db[COLL_RESERVATIONS].find({"flightId": flight_id}))

    def get_tickets_by_flight(self, flight_id: str) -> list[dict[str, Any]]:
        return list(self.db[COLL_TICKETS].find({"flightId": flight_id}))

    def get_passengers_by_ids(self, passenger_ids: list[str]) -> list[dict[str, Any]]:
        if not passenger_ids:
            return []
        return list(self.db[COLL_PASSENGERS].find({"_id": {"$in": passenger_ids}}))

    def get_passenger_by_id(self, passenger_id: str) -> dict[str, Any] | None:
        return self.db[COLL_PASSENGERS].find_one({"_id": passenger_id})
#heriberto vargas