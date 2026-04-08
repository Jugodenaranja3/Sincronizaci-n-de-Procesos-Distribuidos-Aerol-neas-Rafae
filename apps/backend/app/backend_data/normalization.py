"""Normalización obligatoria: vuelos futuros en estado SCHEDULED."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.backend_data.models import Flight
from app.backend_data.time_utils import utc_now_ms

_TERMINAL = frozenset({"CANCELLED", "COMPLETED", "LANDED"})


def normalize_future_flights_to_scheduled(session: Session) -> int:
    """
    Todo vuelo con salida estrictamente en el futuro queda en SCHEDULED,
    salvo estados terminales explícitos (p. ej. CANCELLED).
    """
    now_ms = utc_now_ms()
    rows = session.scalars(
        select(Flight).where(
            Flight.scheduled_departure_utc_ms > now_ms,
            Flight.status.not_in(_TERMINAL),
        )
    ).all()
    updated = 0
    for f in rows:
        if f.status != "SCHEDULED":
            f.status = "SCHEDULED"
            updated += 1
    return updated
