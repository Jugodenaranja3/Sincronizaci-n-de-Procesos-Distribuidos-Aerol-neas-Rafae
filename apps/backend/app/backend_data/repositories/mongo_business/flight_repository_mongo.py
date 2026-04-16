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
        day_start_ms: int | None = None,
        day_end_ms: int | None = None,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {}

        if origin:
            query["originAirportCode"] = origin.strip().upper()

        if destination:
            query["destinationAirportCode"] = destination.strip().upper()

        if day_start_ms is not None or day_end_ms is not None:
            range_query: dict[str, Any] = {}
            if day_start_ms is not None:
                range_query["$gte"] = int(day_start_ms)
            if day_end_ms is not None:
                range_query["$lt"] = int(day_end_ms)
            query["scheduledDepartureDateTimeUtcMs"] = range_query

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