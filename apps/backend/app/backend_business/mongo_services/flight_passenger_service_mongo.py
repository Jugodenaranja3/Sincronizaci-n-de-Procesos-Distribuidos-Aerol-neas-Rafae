from __future__ import annotations

from ...backend_data.mongo_seed import COLL_PASSENGERS, COLL_SEATS
from ...backend_data.database import get_mongo_db
from ...backend_data.repositories.mongo_business.flight_passenger_repository_mongo import (
    MongoFlightPassengerRepository,
)


class MongoFlightPassengerService:
    def __init__(self) -> None:
        self.db = get_mongo_db()
        self.repo = MongoFlightPassengerRepository(self.db)

    def list_passengers_for_flight(self, flight_id: str) -> list[dict]:
        reservations = self.repo.get_reservations_by_flight(flight_id)
        tickets = self.repo.get_tickets_by_flight(flight_id)

        passenger_ids = []
        seen = set()

        for row in reservations + tickets:
            pid = row.get("passengerId")
            if pid and pid not in seen:
                seen.add(pid)
                passenger_ids.append(pid)

        return self.repo.get_passengers_by_ids(passenger_ids)

    def list_seat_assignments_for_flight(self, flight_id: str) -> list[dict]:
        reservations = self.repo.get_reservations_by_flight(flight_id)
        tickets = self.repo.get_tickets_by_flight(flight_id)

        seats = list(self.db[COLL_SEATS].find({"flightId": flight_id}))
        passengers = list(self.db[COLL_PASSENGERS].find({}))

        seat_by_id = {s.get("_id"): s for s in seats}
        passenger_by_id = {p.get("_id"): p for p in passengers}

        by_seat: dict[str, dict] = {}

        for reservation in reservations:
            seat_id = reservation.get("seatId")
            if not seat_id:
                continue
            if reservation.get("reservationStatus") != "ACTIVE":
                continue

            seat = seat_by_id.get(seat_id) or {}
            passenger = passenger_by_id.get(reservation.get("passengerId"))
            by_seat[seat_id] = {
                "seatId": seat_id,
                "seatNumber": seat.get("seatNumber", ""),
                "seatState": seat.get("seatState", "RESERVED"),
                "assignmentType": "RESERVATION",
                "assignmentStatus": reservation.get("reservationStatus", "ACTIVE"),
                "reservationId": reservation.get("_id"),
                "ticketId": None,
                "ticketNumber": None,
                "passengerId": reservation.get("passengerId"),
                "passportNumber": passenger.get("passportNumber") if passenger else None,
                "fullName": passenger.get("fullName") if passenger else None,
                "email": passenger.get("email") if passenger else None,
            }

        for ticket in tickets:
            seat_id = ticket.get("seatId")
            if not seat_id:
                continue
            if ticket.get("ticketStatus") not in {"PAID", "REFUND_PENDING", "REFUNDED"}:
                continue

            seat = seat_by_id.get(seat_id) or {}
            passenger = passenger_by_id.get(ticket.get("passengerId"))
            by_seat[seat_id] = {
                "seatId": seat_id,
                "seatNumber": seat.get("seatNumber", ""),
                "seatState": seat.get("seatState", "SOLD"),
                "assignmentType": "TICKET",
                "assignmentStatus": ticket.get("ticketStatus", "PAID"),
                "reservationId": None,
                "ticketId": ticket.get("_id"),
                "ticketNumber": ticket.get("ticketNumber"),
                "passengerId": ticket.get("passengerId"),
                "passportNumber": passenger.get("passportNumber") if passenger else None,
                "fullName": passenger.get("fullName") if passenger else None,
                "email": passenger.get("email") if passenger else None,
            }

        return list(by_seat.values())
#heriberto vargas