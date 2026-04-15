from __future__ import annotations

from typing import Any

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.refund_repository_mongo import (
    MongoRefundRepository,
)


class MongoRefundService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.repo = MongoRefundRepository(self.db)

    def refund_request(
        self,
        *,
        ticket_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        ticket = self.repo.get_ticket(ticket_id)
        if ticket is None:
            return None, "TICKET_NOT_FOUND"

        if ticket.get("ticketStatus") != "PAID":
            return None, "TICKET_NOT_PAID"

        seat_id = ticket.get("seatId")
        if not seat_id:
            return None, "SEAT_NOT_FOUND"

        seat = self.repo.get_seat(seat_id)
        if seat is None:
            return None, "SEAT_NOT_FOUND"

        self.repo.set_refund_pending(
            ticket_id=ticket_id,
            seat_id=seat_id,
        )

        ticket["ticketStatus"] = "REFUND_PENDING"
        seat["seatState"] = "REFUND_PENDING"

        return {
            "ticket": ticket,
            "seat": seat,
        }, None

    def refund_confirm(
        self,
        *,
        ticket_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        ticket = self.repo.get_ticket(ticket_id)
        if ticket is None:
            return None, "TICKET_NOT_FOUND"

        if ticket.get("ticketStatus") != "REFUND_PENDING":
            return None, "TICKET_NOT_REFUND_PENDING"

        seat_id = ticket.get("seatId")
        if not seat_id:
            return None, "SEAT_NOT_FOUND"

        seat = self.repo.get_seat(seat_id)
        if seat is None:
            return None, "SEAT_NOT_FOUND"

        self.repo.set_refunded(
            ticket_id=ticket_id,
            seat_id=seat_id,
        )

        ticket["ticketStatus"] = "REFUNDED"
        seat["seatState"] = "REFUNDED_AVAILABLE"

        return {
            "ticket": ticket,
            "seat": seat,
        }, None
#heriberto vargas