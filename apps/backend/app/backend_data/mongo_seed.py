"""
MongoDB collection setup and seed loader for NODE_3 (arp_node3).

Design philosophy for NODE_3:
  MongoDB is not a relational clone of the PostgreSQL schema. Collections are
  designed to be document-friendly while preserving functional equivalence:

  Collection           Purpose
  ─────────────────────────────────────────────────────────────────────────
  flights              Flight documents (loaded from CSV)
  seats                Seat state documents per flight (seeded separately)
  passengers           Passenger profile documents
  reservations         Reservation documents
  tickets              Ticket documents
  cost_matrix_economy  Economy cost matrix pairs (from input CSV)
  cost_matrix_first_class  First-class cost matrix pairs
  time_matrix          Duration matrix pairs
  distributed_events   Distributed event log (equivalent to PG table)
  sync_replica_logs    Replication attempt log (equivalent to PG table)
  flight_status_history  Immutable status-change audit log
  distributed_nodes    Node topology registry
  route_query_results  Cached route computation results (mirrors PG table)

Public entry points:
  setup_mongo_collections()   → create collections + indexes only (no data)
  seed_mongo_from_inputs()    → wipe + setup + load data from CSV/matrix files
"""

from __future__ import annotations

import csv
import uuid
from pathlib import Path

from pymongo import ASCENDING, DESCENDING

from .csv_load import _csv_fieldnames, _norm_row, practica_row_dep_utc_ms
from config.app_settings import (
    PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION,
    DEFAULT_ECONOMY_ROWS,
    DEFAULT_FIRST_CLASS_ROWS,
    DEFAULT_SEATS_PER_ROW,
    INITIAL_SOLD_PERCENTAGE,
    INITIAL_RESERVED_PERCENTAGE,
    SEAT_SEED_MAX_FLIGHTS,
)
from .database import get_mongo_db
from .time_utils import parse_iso_to_utc_ms, utc_now_ms


# ---------------------------------------------------------------------------
# COLLECTION NAMES (single source of truth for this module)
# ---------------------------------------------------------------------------

COLL_FLIGHTS = "flights"
COLL_SEATS = "seats"
COLL_PASSENGERS = "passengers"
COLL_RESERVATIONS = "reservations"
COLL_TICKETS = "tickets"
COLL_COST_MATRIX_ECONOMY = "cost_matrix_economy"
COLL_COST_MATRIX_FIRST_CLASS = "cost_matrix_first_class"
COLL_TIME_MATRIX = "time_matrix"
COLL_DISTRIBUTED_EVENTS = "distributed_events"
COLL_SYNC_REPLICA_LOGS = "sync_replica_logs"
COLL_FLIGHT_STATUS_HISTORY = "flight_status_history"
COLL_DISTRIBUTED_NODES = "distributed_nodes"
COLL_ROUTE_QUERY_RESULTS = "route_query_results"

# Collections that carry full data (as opposed to reference-only collections)
DATA_COLLECTIONS = (
    COLL_FLIGHTS,
    COLL_SEATS,
    COLL_PASSENGERS,
    COLL_RESERVATIONS,
    COLL_TICKETS,
    COLL_COST_MATRIX_ECONOMY,
    COLL_COST_MATRIX_FIRST_CLASS,
    COLL_TIME_MATRIX,
    COLL_DISTRIBUTED_EVENTS,
    COLL_SYNC_REPLICA_LOGS,
    COLL_FLIGHT_STATUS_HISTORY,
    COLL_DISTRIBUTED_NODES,
    COLL_ROUTE_QUERY_RESULTS,
)


# ---------------------------------------------------------------------------
# COLLECTION + INDEX SETUP (schema-only, no data)
# ---------------------------------------------------------------------------


def setup_mongo_collections() -> None:
    """
    Ensure all collections exist and carry the correct indexes.

    Drops and rebuilds all non-_id indexes on every managed collection so that
    index spec changes (e.g. adding unique/sparse) are applied cleanly.
    This is safe to call on empty databases and during schema upgrades.

    Does NOT insert or delete any documents.
    """
    db = get_mongo_db()

    # Drop all non-_id indexes first so changed specs are applied cleanly.
    for coll_name in DATA_COLLECTIONS:
        try:
            db[coll_name].drop_indexes()
        except Exception:
            pass  # collection may not exist yet — that is fine

    # flights
    db[COLL_FLIGHTS].create_index([("flightCode", ASCENDING)], unique=True, sparse=True)
    db[COLL_FLIGHTS].create_index([("scheduledDepartureDateTimeUtcMs", ASCENDING)])
    db[COLL_FLIGHTS].create_index([("originAirportCode", ASCENDING), ("destinationAirportCode", ASCENDING)])
    db[COLL_FLIGHTS].create_index([("status", ASCENDING)])

    # seats
    db[COLL_SEATS].create_index([("flightId", ASCENDING), ("seatNumber", ASCENDING)], unique=True)
    db[COLL_SEATS].create_index([("flightId", ASCENDING), ("seatState", ASCENDING)])
    db[COLL_SEATS].create_index([("currentPassengerId", ASCENDING)], sparse=True)

    # passengers
    db[COLL_PASSENGERS].create_index([("passportNumber", ASCENDING)], unique=True)
    db[COLL_PASSENGERS].create_index([("email", ASCENDING)], sparse=True)

    # reservations
    db[COLL_RESERVATIONS].create_index([("flightId", ASCENDING)])
    db[COLL_RESERVATIONS].create_index([("seatId", ASCENDING)])
    db[COLL_RESERVATIONS].create_index([("passengerId", ASCENDING)])
    db[COLL_RESERVATIONS].create_index([("reservationStatus", ASCENDING)])

    # tickets
    db[COLL_TICKETS].create_index([("ticketNumber", ASCENDING)], unique=True)
    db[COLL_TICKETS].create_index([("passengerId", ASCENDING)])
    db[COLL_TICKETS].create_index([("flightId", ASCENDING)], sparse=True)
    db[COLL_TICKETS].create_index([("seatId", ASCENDING)], sparse=True)
    db[COLL_TICKETS].create_index([("ticketStatus", ASCENDING)])

    # matrix collections (no special indexes beyond _id)
    # cost_matrix_economy, cost_matrix_first_class, time_matrix
    for coll in (COLL_COST_MATRIX_ECONOMY, COLL_COST_MATRIX_FIRST_CLASS, COLL_TIME_MATRIX):
        db[coll].create_index(
            [("originAirportCode", ASCENDING), ("destinationAirportCode", ASCENDING)],
            unique=True,
            sparse=True,
        )

    # distributed_events — mirrors DistributedEvent ORM + sync_logic.DistributedEvent fields
    db[COLL_DISTRIBUTED_EVENTS].create_index([("lamportTime", ASCENDING)])
    db[COLL_DISTRIBUTED_EVENTS].create_index(
        [("originNodeId", ASCENDING), ("eventType", ASCENDING)]
    )
    db[COLL_DISTRIBUTED_EVENTS].create_index([("flightId", ASCENDING), ("seatId", ASCENDING)])
    db[COLL_DISTRIBUTED_EVENTS].create_index([("eventStatus", ASCENDING)])
    db[COLL_DISTRIBUTED_EVENTS].create_index([("physicalTimestamp", DESCENDING)])

    # sync_replica_logs — mirrors SyncReplicaLog ORM
    db[COLL_SYNC_REPLICA_LOGS].create_index(
        [("distributedEventId", ASCENDING), ("targetNodeId", ASCENDING)]
    )
    db[COLL_SYNC_REPLICA_LOGS].create_index(
        [("sourceNodeId", ASCENDING), ("replicationStatus", ASCENDING)]
    )
    db[COLL_SYNC_REPLICA_LOGS].create_index([("sentAtUtcMs", DESCENDING)], sparse=True)

    # flight_status_history — mirrors FlightStatusHistory ORM
    db[COLL_FLIGHT_STATUS_HISTORY].create_index([("flightId", ASCENDING), ("changedAtUtcMs", ASCENDING)])
    db[COLL_FLIGHT_STATUS_HISTORY].create_index([("changedByNodeId", ASCENDING)])

    # distributed_nodes — mirrors DistributedNode ORM
    db[COLL_DISTRIBUTED_NODES].create_index([("nodeId", ASCENDING)], unique=True)

    # route_query_results — mirrors RouteQueryResult ORM
    db[COLL_ROUTE_QUERY_RESULTS].create_index(
        [("originAirportCode", ASCENDING), ("destinationAirportCode", ASCENDING), ("criterion", ASCENDING)]
    )
    db[COLL_ROUTE_QUERY_RESULTS].create_index([("computedAtUtcMs", DESCENDING)])


# ---------------------------------------------------------------------------
# INTERNAL CSV HELPERS (unchanged from original)
# ---------------------------------------------------------------------------


def _read_flights_docs(path: Path) -> list[dict]:
    fields = _csv_fieldnames(path)
    practica = "flight_date" in fields and "flight_time" in fields and "aircraft_id" in fields
    docs: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if practica:
            for idx, row in enumerate(reader, start=1):
                r = _norm_row(row)
                origin = r.get("origin", "").strip()
                dest = r.get("destination", "").strip()
                fd = r.get("flight_date", "").strip()
                ft = r.get("flight_time", "").strip()
                if not origin or not dest or not fd or not ft:
                    continue
                dep_ms = practica_row_dep_utc_ms(fd, ft)
                aid = r.get("aircraft_id", "").strip()
                reg = (f"AID-{aid}" if aid else None) if PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION else None
                docs.append(
                    {
                        "_id": str(uuid.uuid4()),
                        "flightCode": f"ARP{idx:07d}",
                        "scheduledDepartureDateTimeUtcMs": dep_ms,
                        "originAirportCode": origin,
                        "destinationAirportCode": dest,
                        "status": (r.get("status") or "SCHEDULED").strip(),
                        "aircraftRegistration": reg,
                        "aircraftFleetId": aid if aid else None,
                    }
                )
        else:
            for row in reader:
                r = _norm_row(row)
                code = (r.get("flightCode") or "").strip()
                origin = (r.get("originAirportCode") or r.get("origin") or "").strip()
                dest = (r.get("destinationAirportCode") or r.get("destination") or "").strip()
                if not code or not origin or not dest:
                    continue
                if r.get("scheduledDepartureDateTimeUtcMs"):
                    dep_ms = int(float(r["scheduledDepartureDateTimeUtcMs"]))
                else:
                    iso = r.get("scheduledDepartureDateTime") or ""
                    dep_ms = parse_iso_to_utc_ms(iso)
                reg = r.get("aircraftRegistration") or ""
                docs.append(
                    {
                        "_id": str(uuid.uuid4()),
                        "flightCode": code,
                        "scheduledDepartureDateTimeUtcMs": dep_ms,
                        "originAirportCode": origin,
                        "destinationAirportCode": dest,
                        "status": (r.get("status") or "SCHEDULED").strip(),
                        "aircraftRegistration": reg.strip() or None,
                    }
                )
    return docs


def _matrix_pairs(path: Path) -> list[dict]:
    out: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            o = (row.get("originAirportCode") or row.get("origin") or "").strip()
            d = (row.get("destinationAirportCode") or row.get("destination") or "").strip()
            v = row.get("value") or row.get("cost") or row.get("minutes")
            if o and d and v not in (None, ""):
                out.append({"originAirportCode": o, "destinationAirportCode": d, "value": int(float(v))})
    return out


def _read_passengers_docs(path: Path) -> list[dict]:
    docs: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            r = _norm_row(row)
            passport = r.get("passport_number", "").strip()
            full_name = r.get("full_name", "").strip()
            if not passport or not full_name:
                continue
            email = r.get("email", "").strip() or None
            docs.append(
                {
                    "_id": str(uuid.uuid4()),
                    "passportNumber": passport,
                    "fullName": full_name,
                    "email": email,
                }
            )
    return docs



def seed_mongo_seats_for_flights(
    *,
    max_flights: int | None,
    seed: int = 42,
    collection_is_empty: bool = False,
) -> int:
    """
    Seed seat documents in MongoDB for the first N flights ordered by
    scheduledDepartureDateTimeUtcMs ascending.

    This mirrors the PostgreSQL seat seeding strategy:
    - uses DEFAULT_ECONOMY_ROWS, DEFAULT_FIRST_CLASS_ROWS, DEFAULT_SEATS_PER_ROW
    - applies INITIAL_SOLD_PERCENTAGE and INITIAL_RESERVED_PERCENTAGE
    - skips flights that already have seat documents
    """
    import random
    import string
    import uuid

    db = get_mongo_db()
    rng = random.Random(seed)

    cursor = db[COLL_FLIGHTS].find({}).sort("scheduledDepartureDateTimeUtcMs", 1)
    if max_flights is not None:
        cursor = cursor.limit(max_flights)

    flights = list(cursor)
    total_inserted = 0
    bulk_docs: list[dict] = []
    insert_chunk_size = 30000

    for flight in flights:
        flight_id = flight["_id"]

        if not collection_is_empty:
            existing = db[COLL_SEATS].find_one({"flightId": flight_id})
            if existing is not None:
                continue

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

        seats: list[dict] = []
        for seat_number, seat_class in labels:
            seats.append(
                {
                    "_id": str(uuid.uuid4()),
                    "flightId": flight_id,
                    "seatNumber": seat_number,
                    "seatClass": seat_class,
                    "seatState": "AVAILABLE",
                    "currentPassengerId": "",
                    "currentReservationId": "",
                    "currentTicketId": "",
                    "version": 0,
                    "lastStateChangedAtUtcMs": 0,
                    "lastStateChangedByNodeId": "NODE_3",
                }
            )

        n = len(seats)
        sold_n = max(0, min(n, round(n * INITIAL_SOLD_PERCENTAGE / 100)))
        rem = n - sold_n
        res_n = max(0, min(rem, round(n * INITIAL_RESERVED_PERCENTAGE / 100)))

        idx = list(range(n))
        rng.shuffle(idx)
        sold_idx = set(idx[:sold_n])
        res_idx = set(idx[sold_n : sold_n + res_n])

        for i, seat in enumerate(seats):
            if i in sold_idx:
                seat["seatState"] = "SOLD"
            elif i in res_idx:
                seat["seatState"] = "RESERVED"

        if seats:
            bulk_docs.extend(seats)
            total_inserted += len(seats)
            if len(bulk_docs) >= insert_chunk_size:
                db[COLL_SEATS].insert_many(bulk_docs, ordered=False)
                bulk_docs.clear()

    if bulk_docs:
        db[COLL_SEATS].insert_many(bulk_docs, ordered=False)

    return total_inserted


# ---------------------------------------------------------------------------
# FULL SEED ENTRY POINT
# ---------------------------------------------------------------------------


def seed_mongo_from_inputs(
    flights_path: Path,
    matrix_input_dir: Path | None = None,
    passengers_path: Path | None = None,
    *,
    wipe: bool = True,
) -> dict[str, int]:
    """
    Load flight documents and matrix data into MongoDB NODE_3.

    When wipe=True: drops all data collections before loading.
    Always calls setup_mongo_collections() to ensure indexes exist.

    Loads:
    - flights
    - cost/time matrices
    - seats (according to SEAT_SEED_MAX_FLIGHTS)
    - passengers when passengers_path is provided and exists
    """
    db = get_mongo_db()
    counts: dict[str, int] = {}

    if wipe:
        for name in DATA_COLLECTIONS:
            db[name].drop()

    # Ensure all collections and indexes are in place
    setup_mongo_collections()

    # Load flights
    if flights_path.exists():
        docs = _read_flights_docs(flights_path)
        if docs:
            for i in range(0, len(docs), 5000):
                db[COLL_FLIGHTS].insert_many(docs[i: i + 5000])
        counts[COLL_FLIGHTS] = len(docs)
    else:
        counts[COLL_FLIGHTS] = 0

    # Load cost/time matrices
    matrices_loaded = 0
    if matrix_input_dir is not None:
        for fname, coll in (
            ("cost_matrix_economy.csv", COLL_COST_MATRIX_ECONOMY),
            ("cost_matrix_first_class.csv", COLL_COST_MATRIX_FIRST_CLASS),
            ("time_matrix.csv", COLL_TIME_MATRIX),
        ):
            p = matrix_input_dir / fname
            if p.exists():
                pairs = _matrix_pairs(p)
                if pairs:
                    db[coll].insert_many(pairs)
                counts[coll] = len(pairs)
                matrices_loaded += len(pairs)

    # Load seats using the same seat-limit policy as PostgreSQL.
    seats_loaded = seed_mongo_seats_for_flights(
        max_flights=SEAT_SEED_MAX_FLIGHTS,
        collection_is_empty=wipe,
    )
    counts[COLL_SEATS] = seats_loaded

    # Load passengers if provided
    if passengers_path is not None and passengers_path.exists():
        p_docs = _read_passengers_docs(passengers_path)
        if p_docs:
            db[COLL_PASSENGERS].insert_many(p_docs, ordered=False)
        counts[COLL_PASSENGERS] = len(p_docs)
    else:
        counts[COLL_PASSENGERS] = 0

    counts["matrices_total"] = matrices_loaded
    counts["seededAtUtcMs"] = utc_now_ms()
    return counts