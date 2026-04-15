from __future__ import annotations

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.ticket_receipt_repository_mongo import (
    MongoTicketReceiptRepository,
)


class MongoTicketReceiptService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.repo = MongoTicketReceiptRepository(self.db)

    def get_receipt(self, ticket_id: str) -> dict | None:
        ticket = self.repo.get_ticket(ticket_id)
        if ticket is None:
            return None

        passenger = self.repo.get_passenger(ticket["passengerId"]) if ticket.get("passengerId") else None
        flight = self.repo.get_flight(ticket["flightId"]) if ticket.get("flightId") else None
        seat = self.repo.get_seat(ticket["seatId"]) if ticket.get("seatId") else None

        return {
            "ticket": ticket,
            "passenger": passenger,
            "flight": flight,
            "seat": seat,
        }
#heriberto vargas