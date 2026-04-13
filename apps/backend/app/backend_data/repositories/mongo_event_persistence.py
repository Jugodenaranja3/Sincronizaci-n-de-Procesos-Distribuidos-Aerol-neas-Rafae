"""
MongoDB persistence helpers for distributed runtime records on NODE_3.

Mirrors the interface of event_persistence.py for PostgreSQL but writes to
and reads from the MongoDB collections defined in mongo_seed.py.

Architecture rule:
  This module belongs to backend_data and must NOT import from sync_logic or
  sync_runtime.  Callers in sync_runtime extract individual fields and pass
  them here — no ORM or sync_logic dataclass objects cross this boundary.

Public entry points:
  mongo_persist_distributed_event(db, *, ...)  → inserted document _id (str)
  mongo_persist_sync_replica_log(db, *, ...)   → None
  mongo_get_seat_state_dict(db, seat_id_str, current_node_id)  → dict | None
  mongo_find_latest_event_for_seat(db, flight_id_str, seat_id_str)
                                               → dict | None
"""

from __future__ import annotations

import uuid as _uuid_mod
from typing import Any

from pymongo.database import Database

from ..mongo_seed import (
    COLL_DISTRIBUTED_EVENTS,
    COLL_SEATS,
    COLL_SYNC_REPLICA_LOGS,
)
from ..time_utils import utc_now_ms


# ---------------------------------------------------------------------------
# DistributedEvent
# ---------------------------------------------------------------------------


def mongo_persist_distributed_event(
    db: Database,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    flight_id: str,
    seat_id: str,
    reservation_id: str = "",
    ticket_id: str = "",
    passenger_id: str = "",
    origin_node_id: str,
    target_node_id: str = "",
    lamport_time: int,
    vector_clock: list[int],
    physical_timestamp_ms: int,
    payload_json: dict[str, Any] | None = None,
    event_status: str = "CREATED",
    conflict_flag: bool = False,
    conflict_resolution_note: str = "",
) -> str:
    """
    Insert a distributed_events document into MongoDB.

    The document _id is a fresh UUID4 string.  Returns the inserted _id so
    the caller can reference it in the replica log.
    """
    doc_id = str(_uuid_mod.uuid4())
    doc: dict[str, Any] = {
        "_id": doc_id,
        "eventType": event_type,
        "entityType": entity_type,
        "entityId": entity_id,
        "flightId": flight_id,
        "seatId": seat_id,
        "reservationId": reservation_id,
        "ticketId": ticket_id,
        "passengerId": passenger_id,
        "originNodeId": origin_node_id,
        "targetNodeId": target_node_id,
        "lamportTime": lamport_time,
        "vectorClock": list(vector_clock),
        "physicalTimestamp": physical_timestamp_ms,
        "payloadJson": dict(payload_json) if payload_json else None,
        "eventStatus": event_status,
        "conflictFlag": conflict_flag,
        "conflictResolutionNote": conflict_resolution_note,
        "createdAtUtcMs": utc_now_ms(),
    }
    db[COLL_DISTRIBUTED_EVENTS].insert_one(doc)
    return doc_id


# ---------------------------------------------------------------------------
# SyncReplicaLog
# ---------------------------------------------------------------------------


def mongo_persist_sync_replica_log(
    db: Database,
    *,
    distributed_event_ref: str,
    source_node_id: str,
    target_node_id: str,
    replication_status: str,
    lamport_time: int,
    vector_clock: list[int],
    sent_at_utc_ms: int | None = None,
    received_at_utc_ms: int | None = None,
    applied_at_utc_ms: int | None = None,
    failure_reason: str | None = None,
) -> None:
    """
    Insert a sync_replica_logs document into MongoDB.

    `distributed_event_ref` is a soft string reference (not FK) — it stores
    the logic event's string ID or the persisted UUID as a str, whichever the
    caller provides.  Truncated to 64 chars to match the PostgreSQL column limit.
    """
    doc: dict[str, Any] = {
        "distributedEventId": distributed_event_ref[:64],
        "sourceNodeId": source_node_id,
        "targetNodeId": target_node_id,
        "replicationStatus": replication_status,
        "lamportTime": lamport_time,
        "vectorClock": list(vector_clock),
        "sentAtUtcMs": sent_at_utc_ms,
        "receivedAtUtcMs": received_at_utc_ms,
        "appliedAtUtcMs": applied_at_utc_ms,
        "retryCount": 0,
        "failureReason": failure_reason,
    }
    db[COLL_SYNC_REPLICA_LOGS].insert_one(doc)


# ---------------------------------------------------------------------------
# Seat state read
# ---------------------------------------------------------------------------


def mongo_get_seat_state_dict(
    db: Database,
    seat_id_str: str,
    *,
    current_node_id: str,
) -> dict[str, Any] | None:
    """
    Return a dict matching the SeatStateResponse contract for a given seat.

    Looks up the seat by _id (UUID string).  Returns None if not found.
    `current_node_id` is used as the fallback `lastStateChangedByNodeId` when
    the seat document's audit field is absent.
    """
    doc = db[COLL_SEATS].find_one({"_id": seat_id_str})
    if doc is None:
        return None

    return {
        "flightId": str(doc.get("flightId", "")),
        "seatId": str(doc.get("_id", seat_id_str)),
        "seatNumber": doc.get("seatNumber", seat_id_str),
        "seatState": doc.get("seatState", "AVAILABLE"),
        "currentPassengerId": str(doc.get("currentPassengerId") or ""),
        "currentReservationId": "",
        "currentTicketId": "",
        "version": doc.get("version", 0) or 0,
        "lastStateChangeAt": doc.get("lastStateChangedAtUtcMs") or 0,
        "lastStateChangedByNodeId": doc.get("lastStateChangedByNodeId") or current_node_id,
    }


# ---------------------------------------------------------------------------
# Event lookup for conflict detection
# ---------------------------------------------------------------------------


def mongo_find_latest_event_for_seat(
    db: Database,
    flight_id_str: str,
    seat_id_str: str,
) -> dict[str, Any] | None:
    """
    Return the most recently recorded distributed_events document for a
    (flight_id, seat_id) pair, ordered by physicalTimestamp descending.

    Used by sync_runtime on NODE_3 to find a potentially conflicting local
    event when evaluating an incoming replicated event.

    Returns None if no event exists for that seat.
    """
    return db[COLL_DISTRIBUTED_EVENTS].find_one(
        {"flightId": flight_id_str, "seatId": seat_id_str},
        sort=[("physicalTimestamp", -1)],
    )
