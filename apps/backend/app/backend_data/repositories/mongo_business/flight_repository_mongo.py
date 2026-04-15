from __future__ import annotations

from typing import Any

from bson import ObjectId
from pymongo.database import Database

from ...mongo_seed import COLL_FLIGHTS, COLL_SEATS


def _maybe_object_id(value: str) -> Any:
    try:
        return ObjectId(value)
    except Exception:
        return value


class MongoFlightRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def search_flights(
        self,
        *,
        origin: str | None = None,
        destination: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}

        if origin:
            query["originAirportCode"] = origin.strip().upper()

        if destination:
            query["destinationAirportCode"] = destination.strip().upper()

        cursor = (
            self.db[COLL_FLIGHTS]
            .find(query)
            .sort("scheduledDepartureDateTimeUtcMs", 1)
            .limit(limit)
        )

        return list(cursor)

    def get_flight(self, flight_id: str) -> dict[str, Any] | None:
        mongo_id = _maybe_object_id(flight_id)
        return self.db[COLL_FLIGHTS].find_one({"_id": mongo_id})

    def list_seats_for_flight(self, flight_id: str) -> list[dict[str, Any]]:
        mongo_id = _maybe_object_id(flight_id)
        cursor = (
            self.db[COLL_SEATS]
            .find({"flightId": mongo_id})
            .sort("seatNumber", 1)
        )
        return list(cursor)