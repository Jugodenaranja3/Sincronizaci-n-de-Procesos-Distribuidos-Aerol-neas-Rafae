"""Shared utilities for seat-state transitions and derived Flight counter updates.

This module is the single authoritative location for the counter delta logic so
that both the origin-node business API and the peer-node replication apply path
use identical arithmetic without duplication.
"""

from __future__ import annotations

from typing import Optional

from .models import Flight


_AVAILABLE_STATES: frozenset[str] = frozenset({"AVAILABLE", "REFUNDED_AVAILABLE"})


def update_flight_seat_counters(
    flight: Optional[Flight],
    seat_class: str,
    old_state: str,
    new_state: str,
) -> None:
    """Apply ±1 counter deltas on *flight* for a single seat state transition.

    Counter bucket mapping
    ----------------------
    AVAILABLE / REFUNDED_AVAILABLE  →  "available"
    RESERVED                        →  "reserved"
    SOLD                            →  "sold"
    REFUND_PENDING                  →  no bucket (gap while pending)

    Guards
    ------
    - Returns immediately if *flight* is None (unseeded or FK missing).
    - Skips any counter whose current DB value is None (unseeded flight has
      NULL counters; touching them would produce NULL arithmetic errors).
    """
    if flight is None:
        return

    is_eco = seat_class == "ECONOMY"

    def _field(bucket: str) -> str:
        prefix = "economy_seats" if is_eco else "first_class_seats"
        return f"{prefix}_{bucket}"

    def _adj(bucket: str, delta: int) -> None:
        cur = getattr(flight, _field(bucket), None)
        if cur is not None:
            setattr(flight, _field(bucket), cur + delta)

    def _bucket(state: str) -> Optional[str]:
        if state in _AVAILABLE_STATES:
            return "available"
        if state == "RESERVED":
            return "reserved"
        if state == "SOLD":
            return "sold"
        return None  # REFUND_PENDING has no dedicated counter bucket

    old_bucket = _bucket(old_state)
    new_bucket = _bucket(new_state)

    if old_bucket:
        _adj(old_bucket, -1)
    if new_bucket:
        _adj(new_bucket, +1)
