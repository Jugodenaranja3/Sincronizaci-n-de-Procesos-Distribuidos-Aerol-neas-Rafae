from __future__ import annotations

from typing import Any
import uuid

from pymongo.database import Database

from ...mongo_seed import COLL_TICKETS, COLL_SEATS, COLL_RESERVATIONS


class MongoTicketRepository:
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

    def find_active_reservation_by_seat_id(self, seat_id: str) -> dict[str, Any] | None:
        return self.db[COLL_RESERVATIONS].find_one(
            {
                "seatId": seat_id,
                "reservationStatus": "ACTIVE",
            }
        )

    def create_ticket(
        self,
        *,
        passenger_id: str,
        flight_id: str,
        seat_id: str,
        price_paid: int,
    ) -> dict[str, Any]:
        doc = {
            "_id": str(uuid.uuid4()),
            "ticketNumber": f"T-{uuid.uuid4().hex[:12].upper()}",
            "passengerId": passenger_id,
            "flightId": flight_id,
            "seatId": seat_id,
            "ticketStatus": "PAID",
            "pricePaid": price_paid,
            "issuedAtUtcMs": None,
            "pdfPath": None,
            "lamportTime": 0,
            "vectorClockSnapshot": None,
        }
        self.db[COLL_TICKETS].insert_one(doc)
        return doc

    def set_seat_sold(
        self,
        *,
        seat_id: str,
        passenger_id: str,
    ) -> None:
        self.db[COLL_SEATS].update_one(
            {"_id": seat_id},
            {
                "$set": {
                    "seatState": "SOLD",
                    "currentPassengerId": passenger_id,
                    "lastStateChangedByNodeId": "NODE_3",
                },
                "$inc": {"version": 1},
            },
        )
