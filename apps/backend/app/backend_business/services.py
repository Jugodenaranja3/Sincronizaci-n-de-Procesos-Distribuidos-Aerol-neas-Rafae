from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.backend_data.models import Flight, Seat
from app.backend_data.repositories.base import BaseRepository


class FlightService(BaseRepository):
    """Servicios de lectura de vuelos para Persona 2.

    Usa los modelos de backend_data y devuelve entidades ORM;
    el router se encarga de mapearlas a schemas Pydantic.
    """

    def search_flights(
        self,
        *,
        origin: Optional[str] = None,
        destination: Optional[str] = None,
        limit: int = 100,
    ) -> List[Flight]:
        stmt: Select[tuple[Flight]] = select(Flight)
        if origin:
            stmt = stmt.where(Flight.origin_airport_code == origin.strip().upper())
        if destination:
            stmt = stmt.where(Flight.destination_airport_code == destination.strip().upper())
        stmt = stmt.order_by(Flight.scheduled_departure_utc_ms).limit(limit)
        return list(self.session.scalars(stmt).all())

    def get_flight(self, flight_id: UUID) -> Optional[Flight]:
        return self.get(Flight, flight_id)

    def list_seats_for_flight(self, flight_id: UUID) -> List[Seat]:
        stmt: Select[tuple[Seat]] = select(Seat).where(Seat.flight_id == flight_id).order_by(Seat.seat_number)
        return list(self.session.scalars(stmt).all())
