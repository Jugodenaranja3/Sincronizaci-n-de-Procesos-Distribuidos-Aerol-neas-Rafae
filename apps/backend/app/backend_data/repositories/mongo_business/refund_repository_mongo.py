from __future__ import annotations

from typing import Any

from pymongo.database import Database

from ...mongo_seed import COLL_TICKETS, COLL_SEATS


class MongoRefundRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_ticket(self, ticket_id: str) -> dict[str, Any] | None:
        return self.db[COLL_TICKETS].find_one({"_id": ticket_id})

    def get_seat(self, seat_id: str) -> dict[str, Any] | None:
        return self.db[COLL_SEATS].find_one({"_id": seat_id})

    def set_refund_pending(
        self,
        *,
        ticket_id: str,
        seat_id: str,
    ) -> None:
        self.db[COLL_TICKETS].update_one(
            {"_id": ticket_id},
            {
                "$set": {
                    "ticketStatus": "REFUND_PENDING",
                }
            },
        )

        self.db[COLL_SEATS].update_one(
            {"_id": seat_id},
            {
                "$set": {
                    "seatState": "REFUND_PENDING",
                    "lastStateChangedByNodeId": "NODE_3",
                },
                "$inc": {"version": 1},
            },
        )

    def set_refunded(
        self,
        *,
        ticket_id: str,
        seat_id: str,
    ) -> None:
        self.db[COLL_TICKETS].update_one(
            {"_id": ticket_id},
            {
                "$set": {
                    "ticketStatus": "REFUNDED",
                }
            },
        )

        self.db[COLL_SEATS].update_one(
            {"_id": seat_id},
            {
                "$set": {
                    "seatState": "REFUNDED_AVAILABLE",
                    "currentPassengerId": "",
                    "lastStateChangedByNodeId": "NODE_3",
                },
                "$inc": {"version": 1},
            },
        )
#heriberto vargas