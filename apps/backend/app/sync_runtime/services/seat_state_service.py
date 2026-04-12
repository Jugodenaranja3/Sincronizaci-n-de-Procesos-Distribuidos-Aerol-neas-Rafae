"""
Persistence-backed seat state reader for sync_runtime.

Reads seat state from the real PostgreSQL Seat table via backend_data and
returns a dict that conforms to the SeatStateResponse internal contract.

Why this lives in sync_runtime:
  - sync_runtime owns the SeatStateResponse contract
  - backend_data owns the raw Seat persistence read (event_persistence module)
  - this service bridges the two: it drives the DB read and maps the result
    to the internal response shape

Public entry points:
  read_seat_state(session, seat_id_str, flight_id_str, current_node_id)
      → dict suitable for SeatStateResponse.model_validate()
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from apps.backend.app.backend_data.repositories.event_persistence import (
    get_seat_state_dict,
)
from ..constants import VALID_NODE_IDS


def read_seat_state(
    session: Session | None,
    seat_id_str: str,
    flight_id_str: str,
    current_node_id: str,
) -> dict[str, Any]:
    """
    Return a SeatStateResponse-compatible dict for the given seat.

    Resolution order:
    1. If a SQLAlchemy session is provided (NODE_1 / NODE_2): look up the Seat
       row in the local PostgreSQL database.
    2. If session is None (NODE_3 / MongoDB-only node): look up the seat
       document in the local MongoDB `seats` collection.
    3. If not found in either storage, return a safe fallback dict.

    `flight_id_str` is used only in the fallback response.
    `current_node_id` must be a valid project node ID (NODE_1/NODE_2/NODE_3).
    """
    if current_node_id not in VALID_NODE_IDS:
        current_node_id = "NODE_1"  # safe fallback — prevents validator rejection

    payload: dict[str, Any] | None = None

    if session is not None:
        # PostgreSQL path (NODE_1, NODE_2)
        payload = get_seat_state_dict(
            session,
            seat_id_str,
            current_node_id=current_node_id,
        )
    else:
        # MongoDB path (NODE_3)
        from apps.backend.app.backend_data.database import get_mongo_db
        from apps.backend.app.backend_data.repositories.mongo_event_persistence import (
            mongo_get_seat_state_dict,
        )
        db = get_mongo_db()
        payload = mongo_get_seat_state_dict(db, seat_id_str, current_node_id=current_node_id)

    if payload is not None:
        return payload

    # Seat not found locally — return a safe fallback dict.
    # SeatStateResponse requires lastStateChangedByNodeId to be a valid node ID.
    return {
        "flightId": flight_id_str,
        "seatId": seat_id_str,
        "seatNumber": seat_id_str,   # best we can do without DB row
        "seatState": "AVAILABLE",
        "currentPassengerId": "",
        "currentReservationId": "",
        "currentTicketId": "",
        "version": 0,
        "lastStateChangeAt": 0,
        "lastStateChangedByNodeId": current_node_id,
    }
