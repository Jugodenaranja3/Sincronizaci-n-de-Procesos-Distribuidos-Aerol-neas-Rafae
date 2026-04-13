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
from pathlib import Path

from pymongo import ASCENDING, DESCENDING

from .csv_load import _csv_fieldnames, _norm_row, practica_row_dep_utc_ms
from config.app_settings import PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION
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


# ---------------------------------------------------------------------------
# FULL SEED ENTRY POINT
# ---------------------------------------------------------------------------


def seed_mongo_from_inputs(
    flights_path: Path,
    matrix_input_dir: Path | None = None,
    *,
    wipe: bool = True,
) -> dict[str, int]:
    """
    Load flight documents and matrix data into MongoDB NODE_3.

    When wipe=True: drops all data collections before loading.
    Always calls setup_mongo_collections() to ensure indexes exist.

    Does NOT load seats, passengers, reservations, or tickets —
    those are populated by separate seed flows when explicitly requested.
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

    counts["matrices_total"] = matrices_loaded
    counts["seededAtUtcMs"] = utc_now_ms()
    return counts
