from __future__ import annotations

from typing import Any

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.passenger_repository_mongo import (
    MongoPassengerRepository,
)
from ...backend_data.repositories.mongo_business.ticket_repository_mongo import (
    MongoTicketRepository,
)


class MongoTicketService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.passenger_repo = MongoPassengerRepository(self.db)
        self.ticket_repo = MongoTicketRepository(self.db)

    def purchase_ticket(
        self,
        *,
        flight_id: str,
        seat_number: str,
        passport_number: str,
        full_name: str,
        email: str | None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        seat = self.ticket_repo.get_seat_by_flight_and_number(
            flight_id=flight_id,
            seat_number=seat_number,
        )
        if seat is None:
            return None, "SEAT_NOT_FOUND"

        if seat.get("seatState") == "SOLD":
            return None, "SEAT_SOLD"

        passenger = self.passenger_repo.find_by_passport(passport_number)
        if passenger is None:
            passenger = self.passenger_repo.create_passenger(
                passport_number=passport_number,
                full_name=full_name,
                email=email,
            )

        reservation = self.ticket_repo.find_active_reservation_by_seat_id(seat["_id"])
        if reservation is not None and reservation.get("passengerId") != passenger["_id"]:
            return None, "SEAT_RESERVED_BY_OTHER"

        ticket = self.ticket_repo.create_ticket(
            passenger_id=passenger["_id"],
            flight_id=flight_id,
            seat_id=seat["_id"],
            price_paid=0,
        )

        self.ticket_repo.set_seat_sold(
            seat_id=seat["_id"],
            passenger_id=passenger["_id"],
        )

        seat["seatState"] = "SOLD"

        return {
            "ticket": ticket,
            "seat": seat,
            "passenger": passenger,
            "reservation": reservation,
        }, None
#heriberto vargas