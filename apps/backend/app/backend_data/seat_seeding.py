"""Generación inicial de asientos y reparto según configurables oficiales."""

from __future__ import annotations

import random
import string
from uuid import uuid4

from sqlalchemy import select, text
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

_SEAT_LABELS: list[tuple[str, str]] = []
for _r in range(1, DEFAULT_ECONOMY_ROWS + 1):
    for _c in range(DEFAULT_SEATS_PER_ROW):
        _SEAT_LABELS.append((f"{_r}{string.ascii_uppercase[_c]}", "ECONOMY"))

_base_r = DEFAULT_ECONOMY_ROWS
for _r in range(1, DEFAULT_FIRST_CLASS_ROWS + 1):
    for _c in range(DEFAULT_SEATS_PER_ROW):
        _SEAT_LABELS.append((f"{_base_r + _r}{string.ascii_uppercase[_c]}", "FIRST"))

_ECO_TOTAL = DEFAULT_ECONOMY_ROWS * DEFAULT_SEATS_PER_ROW
_FST_TOTAL = DEFAULT_FIRST_CLASS_ROWS * DEFAULT_SEATS_PER_ROW
_SEATS_PER_FLIGHT = len(_SEAT_LABELS)


def seed_seats_for_flight(
    session: Session,
    flight: Flight,
    rng: random.Random | None = None,
) -> int:
    rng = rng or random.Random()

    econ_rows = DEFAULT_ECONOMY_ROWS
    first_rows = DEFAULT_FIRST_CLASS_ROWS
    per_row = DEFAULT_SEATS_PER_ROW

    labels: list[tuple[str, str]] = []
    for r in range(1, econ_rows + 1):
        for c in range(per_row):
            labels.append((f"{r}{string.ascii_uppercase[c]}", "ECONOMY"))
    base_r = econ_rows
    for r in range(1, first_rows + 1):
        for c in range(per_row):
            labels.append((f"{base_r + r}{string.ascii_uppercase[c]}", "FIRST"))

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


def seed_seats_all_flights(session: Session, seed: int = 42) -> int:
    # Fast path for PostgreSQL: generate seats directly in SQL.
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        limit_clause = ""
        params: dict[str, int] = {
            "sold_pct": int(INITIAL_SOLD_PERCENTAGE),
            "reserved_pct": int(INITIAL_RESERVED_PERCENTAGE),
        }
        if SEAT_SEED_MAX_FLIGHTS is not None:
            limit_clause = "LIMIT :max_flights"
            params["max_flights"] = int(SEAT_SEED_MAX_FLIGHTS)

        labels_sql = ",\n                ".join(
            [f"('{seat_number}', '{seat_class}')" for seat_number, seat_class in _SEAT_LABELS]
        )

        insert_sql = text(
            f"""
            WITH target_flights AS (
                SELECT f.id
                FROM flights f
                ORDER BY f.scheduled_departure_utc_ms ASC
                {limit_clause}
            ),
            seat_labels(seat_number, seat_class) AS (
                VALUES
                {labels_sql}
            ),
            to_insert AS (
                SELECT
                    (
                        substr(h, 1, 8) || '-' ||
                        substr(h, 9, 4) || '-' ||
                        substr(h, 13, 4) || '-' ||
                        substr(h, 17, 4) || '-' ||
                        substr(h, 21, 12)
                    )::uuid AS id,
                    tf.id AS flight_id,
                    sl.seat_number,
                    sl.seat_class,
                    CASE
                        WHEN bucket < :sold_pct THEN 'SOLD'
                        WHEN bucket < (:sold_pct + :reserved_pct) THEN 'RESERVED'
                        ELSE 'AVAILABLE'
                    END AS seat_state,
                    0 AS version
                FROM target_flights tf
                CROSS JOIN seat_labels sl
                CROSS JOIN LATERAL (
                    SELECT
                        md5(tf.id::text || ':' || sl.seat_number) AS h,
                        mod(abs(('x' || substr(md5(tf.id::text || ':' || sl.seat_number), 1, 8))::bit(32)::int), 100) AS bucket
                ) t
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM seats s
                    WHERE s.flight_id = tf.id
                      AND s.seat_number = sl.seat_number
                )
            ),
            inserted AS (
                INSERT INTO seats (id, flight_id, seat_number, seat_class, seat_state, version)
                SELECT id, flight_id, seat_number, seat_class, seat_state, version
                FROM to_insert
                RETURNING 1
            )
            SELECT count(*) AS inserted_count FROM inserted
            """
        )
        inserted = int(session.execute(insert_sql, params).scalar() or 0)

        counters_sql = text(
            f"""
            WITH target_flights AS (
                SELECT f.id
                FROM flights f
                ORDER BY f.scheduled_departure_utc_ms ASC
                {limit_clause}
            ),
            agg AS (
                SELECT
                    s.flight_id,
                    count(*) FILTER (WHERE s.seat_class = 'ECONOMY') AS eco_total,
                    count(*) FILTER (WHERE s.seat_class = 'FIRST') AS fst_total,
                    count(*) FILTER (WHERE s.seat_class = 'ECONOMY' AND s.seat_state = 'AVAILABLE') AS eco_available,
                    count(*) FILTER (WHERE s.seat_class = 'FIRST' AND s.seat_state = 'AVAILABLE') AS fst_available,
                    count(*) FILTER (WHERE s.seat_class = 'ECONOMY' AND s.seat_state = 'SOLD') AS eco_sold,
                    count(*) FILTER (WHERE s.seat_class = 'FIRST' AND s.seat_state = 'SOLD') AS fst_sold,
                    count(*) FILTER (WHERE s.seat_class = 'ECONOMY' AND s.seat_state = 'RESERVED') AS eco_reserved,
                    count(*) FILTER (WHERE s.seat_class = 'FIRST' AND s.seat_state = 'RESERVED') AS fst_reserved
                FROM seats s
                WHERE s.flight_id IN (SELECT id FROM target_flights)
                GROUP BY s.flight_id
            )
            UPDATE flights f
            SET
                economy_seats_total = agg.eco_total,
                first_class_seats_total = agg.fst_total,
                economy_seats_available = agg.eco_available,
                first_class_seats_available = agg.fst_available,
                economy_seats_sold = agg.eco_sold,
                first_class_seats_sold = agg.fst_sold,
                economy_seats_reserved = agg.eco_reserved,
                first_class_seats_reserved = agg.fst_reserved
            FROM agg
            WHERE f.id = agg.flight_id
            """
        )
        session.execute(counters_sql, params)
        session.flush()
        return inserted

    rng = random.Random(seed)
    q = select(Flight.id).order_by(Flight.scheduled_departure_utc_ms.asc())
    if SEAT_SEED_MAX_FLIGHTS is not None:
        q = q.limit(SEAT_SEED_MAX_FLIGHTS)

    flight_ids = [row[0] for row in session.execute(q).all()]
    if not flight_ids:
        return 0

    existing_flight_ids = {
        row[0]
        for row in session.execute(
            select(Seat.flight_id).where(Seat.flight_id.in_(flight_ids)).distinct()
        ).all()
    }
    target_flight_ids = [fid for fid in flight_ids if fid not in existing_flight_ids]
    if not target_flight_ids:
        return 0

    batch_flights = 500
    total_inserted = 0

    sold_n_total = max(0, min(_SEATS_PER_FLIGHT, round(_SEATS_PER_FLIGHT * INITIAL_SOLD_PERCENTAGE / 100)))
    rem = _SEATS_PER_FLIGHT - sold_n_total
    reserved_n_total = max(0, min(rem, round(_SEATS_PER_FLIGHT * INITIAL_RESERVED_PERCENTAGE / 100)))

    for i in range(0, len(target_flight_ids), batch_flights):
        chunk = target_flight_ids[i : i + batch_flights]
        seat_rows: list[dict] = []
        flight_updates: list[dict] = []

        for flight_id in chunk:
            idx = list(range(_SEATS_PER_FLIGHT))
            rng.shuffle(idx)
            sold_idx = set(idx[:sold_n_total])
            reserved_idx = set(idx[sold_n_total : sold_n_total + reserved_n_total])

            eco_sold = eco_reserved = eco_available = 0
            fst_sold = fst_reserved = fst_available = 0

            for j, (seat_number, seat_class) in enumerate(_SEAT_LABELS):
                seat_state = "AVAILABLE"
                if j in sold_idx:
                    seat_state = "SOLD"
                elif j in reserved_idx:
                    seat_state = "RESERVED"

                if seat_class == "ECONOMY":
                    if seat_state == "SOLD":
                        eco_sold += 1
                    elif seat_state == "RESERVED":
                        eco_reserved += 1
                    else:
                        eco_available += 1
                else:
                    if seat_state == "SOLD":
                        fst_sold += 1
                    elif seat_state == "RESERVED":
                        fst_reserved += 1
                    else:
                        fst_available += 1

                seat_rows.append(
                    {
                        "id": uuid4(),
                        "flight_id": flight_id,
                        "seat_number": seat_number,
                        "seat_class": seat_class,
                        "seat_state": seat_state,
                        "version": 0,
                    }
                )

            flight_updates.append(
                {
                    "id": flight_id,
                    "economy_seats_total": _ECO_TOTAL,
                    "first_class_seats_total": _FST_TOTAL,
                    "economy_seats_sold": eco_sold,
                    "first_class_seats_sold": fst_sold,
                    "economy_seats_reserved": eco_reserved,
                    "first_class_seats_reserved": fst_reserved,
                    "economy_seats_available": eco_available,
                    "first_class_seats_available": fst_available,
                }
            )

        session.bulk_insert_mappings(Seat, seat_rows, render_nulls=True)
        session.bulk_update_mappings(Flight, flight_updates)
        session.flush()
        total_inserted += len(seat_rows)

    return total_inserted
