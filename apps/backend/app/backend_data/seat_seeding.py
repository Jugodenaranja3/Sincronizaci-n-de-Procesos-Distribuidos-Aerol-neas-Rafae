"""Generación inicial de asientos y reparto según configurables oficiales."""

from __future__ import annotations

import random
import string
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Flight, Seat
from config.app_settings import (
    DEFAULT_ECONOMY_ROWS,
    DEFAULT_FIRST_CLASS_ROWS,
    DEFAULT_SEATS_PER_ROW,
    INITIAL_RESERVED_PERCENTAGE,
    INITIAL_SOLD_PERCENTAGE,
    SEAT_SEED_MAX_FLIGHTS,
)


def _build_seat_labels(econ_rows: int, first_rows: int, per_row: int) -> list[tuple[str, str]]:
    labels: list[tuple[str, str]] = []
    for r in range(1, econ_rows + 1):
        for c in range(per_row):
            labels.append((f"{r}{string.ascii_uppercase[c]}", "ECONOMY"))
    base_r = econ_rows
    for r in range(1, first_rows + 1):
        for c in range(per_row):
            labels.append((f"{base_r + r}{string.ascii_uppercase[c]}", "FIRST"))
    return labels


def seed_seats_for_flight(
    session: Session,
    flight: Flight,
    rng: random.Random | None = None,
) -> int:
    rng = rng or random.Random()

    econ_rows = DEFAULT_ECONOMY_ROWS
    first_rows = DEFAULT_FIRST_CLASS_ROWS
    per_row = DEFAULT_SEATS_PER_ROW
    labels = _build_seat_labels(econ_rows, first_rows, per_row)

    existing = session.scalars(select(Seat).where(Seat.flight_id == flight.id)).first()
    if existing:
        return 0

    seats: list[Seat] = []
    for num, cls in labels:
        seats.append(
            Seat(
                id=uuid4(),
                flight_id=flight.id,
                seat_number=num,
                seat_class=cls,
                seat_state="AVAILABLE",
                version=0,
            )
        )

    n = len(seats)
    sold_n = max(0, min(n, round(n * INITIAL_SOLD_PERCENTAGE / 100)))
    rem = n - sold_n
    res_n = max(0, min(rem, round(n * INITIAL_RESERVED_PERCENTAGE / 100)))

    idx = list(range(n))
    rng.shuffle(idx)
    sold_idx = set(idx[:sold_n])
    res_idx = set(idx[sold_n : sold_n + res_n])

    for i, s in enumerate(seats):
        if i in sold_idx:
            s.seat_state = "SOLD"
        elif i in res_idx:
            s.seat_state = "RESERVED"

    session.add_all(seats)

    # Populate derived counters on Flight from the seats just seeded.
    eco_total = sum(1 for s in seats if s.seat_class == "ECONOMY")
    fst_total = sum(1 for s in seats if s.seat_class == "FIRST")

    flight.economy_seats_total = eco_total
    flight.first_class_seats_total = fst_total
    flight.economy_seats_available = sum(1 for s in seats if s.seat_class == "ECONOMY" and s.seat_state == "AVAILABLE")
    flight.first_class_seats_available = sum(1 for s in seats if s.seat_class == "FIRST" and s.seat_state == "AVAILABLE")
    flight.economy_seats_sold = sum(1 for s in seats if s.seat_class == "ECONOMY" and s.seat_state == "SOLD")
    flight.first_class_seats_sold = sum(1 for s in seats if s.seat_class == "FIRST" and s.seat_state == "SOLD")
    flight.economy_seats_reserved = sum(1 for s in seats if s.seat_class == "ECONOMY" and s.seat_state == "RESERVED")
    flight.first_class_seats_reserved = sum(1 for s in seats if s.seat_class == "FIRST" and s.seat_state == "RESERVED")

    return len(seats)


def seed_all_available_seats_for_flight(
    session: Session,
    flight: Flight,
) -> int:
    econ_rows = DEFAULT_ECONOMY_ROWS
    first_rows = DEFAULT_FIRST_CLASS_ROWS
    per_row = DEFAULT_SEATS_PER_ROW
    labels = _build_seat_labels(econ_rows, first_rows, per_row)

    existing = session.scalars(select(Seat).where(Seat.flight_id == flight.id)).first()
    if existing:
        return 0

    seats: list[Seat] = []
    for num, cls in labels:
        seats.append(
            Seat(
                id=uuid4(),
                flight_id=flight.id,
                seat_number=num,
                seat_class=cls,
                seat_state="AVAILABLE",
                version=0,
            )
        )

    session.add_all(seats)

    eco_total = sum(1 for s in seats if s.seat_class == "ECONOMY")
    fst_total = sum(1 for s in seats if s.seat_class == "FIRST")

    flight.economy_seats_total = eco_total
    flight.first_class_seats_total = fst_total
    flight.economy_seats_available = eco_total
    flight.first_class_seats_available = fst_total
    flight.economy_seats_sold = 0
    flight.first_class_seats_sold = 0
    flight.economy_seats_reserved = 0
    flight.first_class_seats_reserved = 0

    return len(seats)


def seed_seats_all_flights(session: Session, seed: int = 42) -> int:
    rng = random.Random(seed)
    total = 0
    q = select(Flight).order_by(Flight.scheduled_departure_utc_ms.asc())
    if SEAT_SEED_MAX_FLIGHTS is not None:
        q = q.limit(SEAT_SEED_MAX_FLIGHTS)
    for flight in session.scalars(q).all():
        total += seed_seats_for_flight(session, flight, rng=rng)
    return total
