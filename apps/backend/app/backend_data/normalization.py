"""Normalización obligatoria: vuelos futuros en estado SCHEDULED."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Flight, FlightStatusHistory
from .time_utils import utc_now_ms

_TERMINAL = frozenset({"CANCELLED", "COMPLETED", "LANDED"})


def normalize_future_flights_to_scheduled(
    session: Session,
    *,
    node_id: str = "SYSTEM",
) -> int:
    """
    Todo vuelo con salida estrictamente en el futuro queda en SCHEDULED,
    salvo estados terminales explícitos (p. ej. CANCELLED).

    Por cada vuelo cuyo estado cambia efectivamente se escribe una fila
    FlightStatusHistory.  Los vuelos que ya estaban en SCHEDULED no
    generan historial.

    `node_id` identifica al actor que realiza la normalización.  El valor
    por defecto "SYSTEM" señala que el cambio fue consecuencia del proceso
    de inicialización de datos, no de una operación distribuida.
    Pasar "NODE_1" o "NODE_2" cuando se invoca desde el script de carga
    del nodo correspondiente.
    """
    now_ms = utc_now_ms()
    rows = session.scalars(
        select(Flight).where(
            Flight.scheduled_departure_utc_ms > now_ms,
            Flight.status.not_in(_TERMINAL),
        )
    ).all()

    updated = 0
    history_rows: list[FlightStatusHistory] = []

    for f in rows:
        if f.status != "SCHEDULED":
            prev_status = f.status
            f.status = "SCHEDULED"
            history_rows.append(
                FlightStatusHistory(
                    flight_id=f.id,
                    status_before=prev_status,
                    status_after="SCHEDULED",
                    changed_by_node_id=node_id,
                    changed_at_utc_ms=now_ms,
                    # Normalization is a local initialization step, not a
                    # distributed event: lamport_time and vector_clock are
                    # left at their zero/null defaults.
                    lamport_time=0,
                    vector_clock=None,
                    physical_timestamp_ms=now_ms,
                    distributed_event_id="",
                )
            )
            updated += 1

    if history_rows:
        session.add_all(history_rows)

    return updated
