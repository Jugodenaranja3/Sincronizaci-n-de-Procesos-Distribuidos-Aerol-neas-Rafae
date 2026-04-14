from __future__ import annotations

from typing import Any

from pymongo.database import Database

from ...mongo_seed import COLL_FLIGHTS, COLL_PASSENGERS, COLL_SEATS, COLL_TICKETS


class MongoTicketReceiptRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_ticket(self, ticket_id: str) -> dict[str, Any] | None:
        return self.db[COLL_TICKETS].find_one({"_id": ticket_id})

    def get_passenger(self, passenger_id: str) -> dict[str, Any] | None:
        return self.db[COLL_PASSENGERS].find_one({"_id": passenger_id})

    def get_flight(self, flight_id: str) -> dict[str, Any] | None:
        return self.db[COLL_FLIGHTS].find_one({"_id": flight_id})

    def get_seat(self, seat_id: str) -> dict[str, Any] | None:
        return self.db[COLL_SEATS].find_one({"_id": seat_id})
#heriberto vargas