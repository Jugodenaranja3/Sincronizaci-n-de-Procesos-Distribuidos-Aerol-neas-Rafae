from __future__ import annotations

from typing import Any
import uuid

from pymongo.database import Database

from ...mongo_seed import COLL_RESERVATIONS, COLL_SEATS


class MongoReservationRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_seat_by_flight_and_number(
        self,
        *,
        flight_id: str,
        seat_number: str,
    ) -> dict[str, Any] | None:
        return self.db[COLL_SEATS].find_one(
            {
                "flightId": flight_id,
                "seatNumber": seat_number.strip(),
            }
        )

    def get_seat_by_id(self, seat_id: str) -> dict[str, Any] | None:
        return self.db[COLL_SEATS].find_one({"_id": seat_id})

    def find_reservation_by_seat_id(self, seat_id: str) -> dict[str, Any] | None:
        return self.db[COLL_RESERVATIONS].find_one({"seatId": seat_id})

    def get_reservation(self, reservation_id: str) -> dict[str, Any] | None:
        return self.db[COLL_RESERVATIONS].find_one({"_id": reservation_id})

    def create_reservation(
        self,
        *,
        flight_id: str,
        seat_id: str,
        passenger_id: str,
    ) -> dict[str, Any]:
        doc = {
            "_id": str(uuid.uuid4()),
            "flightId": flight_id,
            "seatId": seat_id,
            "passengerId": passenger_id,
            "reservationStatus": "ACTIVE",
            "expiresAtUtcMs": None,
            "createdAtUtcMs": None,
            "updatedAtUtcMs": None,
            "lamportTime": 0,
            "vectorClockSnapshot": None,
        }
        self.db[COLL_RESERVATIONS].insert_one(doc)
        return doc

    def cancel_reservation(self, reservation_id: str) -> None:
        self.db[COLL_RESERVATIONS].update_one(
            {"_id": reservation_id},
            {
                "$set": {
                    "reservationStatus": "CANCELLED",
                    "updatedAtUtcMs": None,
                }
            },
        )

    def set_seat_reserved(
        self,
        *,
        seat_id: str,
        passenger_id: str,
    ) -> None:
        self.db[COLL_SEATS].update_one(
            {"_id": seat_id},
            {
                "$set": {
                    "seatState": "RESERVED",
                    "currentPassengerId": passenger_id,
                    "lastStateChangedByNodeId": "NODE_3",
                },
                "$inc": {"version": 1},
            },
        )

    def set_seat_available(self, seat_id: str) -> None:
        self.db[COLL_SEATS].update_one(
            {"_id": seat_id},
            {
                "$set": {
                    "seatState": "AVAILABLE",
                    "currentPassengerId": "",
                    "lastStateChangedByNodeId": "NODE_3",
                },
                "$inc": {"version": 1},
            },
        )
