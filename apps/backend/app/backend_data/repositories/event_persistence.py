"""
Persistence helpers for distributed runtime records.

Provides thin functions that:
  - write DistributedEvent and SyncReplicaLog ORM rows
  - read Seat state as a dict ready for SeatStateResponse
  - find the most recent persisted event for a (flight, seat) pair

Architecture rule:
  This module belongs to backend_data and must NOT import from sync_logic or
  sync_runtime.  Callers in sync_runtime are responsible for converting between
  sync_logic dataclasses and the plain fields this module accepts.

Public entry points:
  persist_distributed_event(session, *, ...)  → DistributedEvent ORM row
  persist_sync_replica_log(session, *, ...)   → SyncReplicaLog ORM row
  get_seat_state_dict(session, seat_id_str, current_node_id)  → dict | None
  find_latest_orm_event_for_seat(session, flight_id_str, seat_id_str)
                                              → DistributedEvent ORM | None
"""

from __future__ import annotations

import uuid as _uuid_mod
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..models import DistributedEvent as DistributedEventORM
from ..models import Seat, SyncReplicaLog
from ..time_utils import utc_now_ms


# ---------------------------------------------------------------------------
# DistributedEvent
# ---------------------------------------------------------------------------


def persist_distributed_event(
    session: Session,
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
) -> DistributedEventORM:
    """
    Insert a DistributedEvent ORM row and add it to the session.

    The ORM PK is a fresh UUID4; the caller references the returned object to
    get the DB-assigned id.  The row is NOT flushed/committed here — the caller
    controls the transaction boundary.

    Fields intentionally NOT imported from sync_logic:
    - The caller (sync_runtime) extracts individual fields from the logic
      dataclass and passes them here.  This keeps backend_data free of
      sync_logic dependencies.
    """
    orm_event = DistributedEventORM(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        flight_id=flight_id,
        seat_id=seat_id,
        reservation_id=reservation_id,
        ticket_id=ticket_id,
        passenger_id=passenger_id,
        origin_node_id=origin_node_id,
        target_node_id=target_node_id,
        lamport_time=lamport_time,
        vector_clock=list(vector_clock),
        physical_timestamp_ms=physical_timestamp_ms,
        payload_json=dict(payload_json) if payload_json else None,
        event_status=event_status,
        conflict_flag=conflict_flag,
        conflict_resolution_note=conflict_resolution_note,
        created_at_utc_ms=utc_now_ms(),
    )
    session.add(orm_event)
    return orm_event


# ---------------------------------------------------------------------------
# SyncReplicaLog
# ---------------------------------------------------------------------------


def persist_sync_replica_log(
    session: Session,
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
) -> SyncReplicaLog:
    """
    Insert a SyncReplicaLog ORM row and add it to the session.

    `distributed_event_ref` is a soft string reference (not FK) — it stores
    the logic event's string ID or the ORM UUID as a str, whichever the caller
    provides.  The value is truncated to 64 chars to match the column limit.
    """
    log_row = SyncReplicaLog(
        distributed_event_id=distributed_event_ref[:64],
        source_node_id=source_node_id,
        target_node_id=target_node_id,
        replication_status=replication_status,
        lamport_time=lamport_time,
        vector_clock=list(vector_clock),
        sent_at_utc_ms=sent_at_utc_ms,
        received_at_utc_ms=received_at_utc_ms,
        applied_at_utc_ms=applied_at_utc_ms,
        retry_count=0,
        failure_reason=failure_reason,
    )
    session.add(log_row)
    return log_row


# ---------------------------------------------------------------------------
# Seat state read
# ---------------------------------------------------------------------------


def get_seat_state_dict(
    session: Session,
    seat_id_str: str,
    *,
    current_node_id: str,
) -> dict[str, Any] | None:
    """
    Return a dict matching the SeatStateResponse contract for a given seat UUID.

    Returns None if the seat does not exist in the local database.
    `current_node_id` is used as the fallback `lastStateChangedByNodeId` when
    the seat's audit field has not been populated yet (new seats start NULL).
    """
    try:
        seat_uuid = _uuid_mod.UUID(seat_id_str)
    except (ValueError, AttributeError):
        return None

    seat: Seat | None = session.get(Seat, seat_uuid)
    if seat is None:
        return None

    return {
        "flightId": str(seat.flight_id),
        "seatId": str(seat.id),
        "seatNumber": seat.seat_number,
        "seatState": seat.seat_state,
        "currentPassengerId": (
            str(seat.current_passenger_id) if seat.current_passenger_id else ""
        ),
        # Reservation/ticket IDs not tracked on Seat directly; left empty.
        # A separate query is needed if these fields must be populated.
        "currentReservationId": "",
        "currentTicketId": "",
        "version": seat.version,
        "lastStateChangeAt": seat.last_state_changed_at_utc_ms or 0,
        "lastStateChangedByNodeId": seat.last_state_changed_by_node_id or current_node_id,
    }


# ---------------------------------------------------------------------------
# Event lookup for conflict detection
# ---------------------------------------------------------------------------


def find_latest_orm_event_for_seat(
    session: Session,
    flight_id_str: str,
    seat_id_str: str,
) -> DistributedEventORM | None:
    """
    Return the most recently recorded DistributedEvent ORM row for a
    (flight_id, seat_id) pair, ordered by physical_timestamp_ms descending.

    Used by sync_runtime to find a potentially conflicting local event when
    evaluating an incoming replicated event.

    Returns None if no event exists for that seat.
    """
    return session.scalar(
        select(DistributedEventORM)
        .where(
            DistributedEventORM.flight_id == flight_id_str,
            DistributedEventORM.seat_id == seat_id_str,
        )
        .order_by(desc(DistributedEventORM.physical_timestamp_ms))
        .limit(1)
    )
