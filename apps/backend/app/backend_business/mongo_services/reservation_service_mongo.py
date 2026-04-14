from __future__ import annotations

from typing import Any

from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.passenger_repository_mongo import (
    MongoPassengerRepository,
)
from ...backend_data.repositories.mongo_business.reservation_repository_mongo import (
    MongoReservationRepository,
)


class MongoReservationService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.passenger_repo = MongoPassengerRepository(self.db)
        self.reservation_repo = MongoReservationRepository(self.db)

    def create_reservation(
        self,
        *,
        flight_id: str,
        seat_number: str,
        passport_number: str,
        full_name: str,
        email: str | None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        seat = self.reservation_repo.get_seat_by_flight_and_number(
            flight_id=flight_id,
            seat_number=seat_number,
        )
        if seat is None:
            return None, "SEAT_NOT_FOUND"

        if seat.get("seatState") != "AVAILABLE":
            return None, "SEAT_NOT_AVAILABLE"

        existing_res = self.reservation_repo.find_reservation_by_seat_id(seat["_id"])
        if existing_res is not None and existing_res.get("reservationStatus") == "ACTIVE":
            return None, "RESERVATION_EXISTS"

        passenger = self.passenger_repo.find_by_passport(passport_number)
        if passenger is None:
            passenger = self.passenger_repo.create_passenger(
                passport_number=passport_number,
                full_name=full_name,
                email=email,
            )

        reservation = self.reservation_repo.create_reservation(
            flight_id=flight_id,
            seat_id=seat["_id"],
            passenger_id=passenger["_id"],
        )

        self.reservation_repo.set_seat_reserved(
            seat_id=seat["_id"],
            passenger_id=passenger["_id"],
        )

        seat["seatState"] = "RESERVED"

        return {
            "reservation": reservation,
            "seat": seat,
            "passenger": passenger,
        }, None

    def cancel_reservation(
        self,
        *,
        reservation_id: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        reservation = self.reservation_repo.get_reservation(reservation_id)
        if reservation is None:
            return None, "RESERVATION_NOT_FOUND"

        seat = self.reservation_repo.get_seat_by_id(reservation["seatId"])
        if seat is None:
            return None, "SEAT_NOT_FOUND"

        if reservation.get("reservationStatus") != "ACTIVE":
            return None, "RESERVATION_NOT_ACTIVE"

        if seat.get("seatState") == "SOLD":
            return None, "SEAT_SOLD"

        self.reservation_repo.cancel_reservation(reservation_id)
        self.reservation_repo.set_seat_available(reservation["seatId"])

        reservation["reservationStatus"] = "CANCELLED"
        seat["seatState"] = "AVAILABLE"

        return {
            "reservation": reservation,
            "seat": seat,
        }, None
