"""
Purpose:
Centralize timeout calculations for distributed runtime operations. This module
reads the configured timeout and provides helper functions to determine whether
a distributed operation must be rejected due to elapsed time.
Owner:
Persona 4 - sync_runtime
Inputs:
Operation start timestamps, optional current timestamps and optional timeout overrides.
Outputs:
Boolean timeout decisions, remaining time calculations and guarded timeout checks.
Dependencies:
os
time
sync_runtime.internal_errors
Config keys used:
DISTRIBUTED_TIMEOUT_SECONDS
Related endpoints:
POST /internal/v1/events/replicate
POST /internal/v1/events/ack
POST /internal/v1/events/reject
Related entities:
DistributedEvent
SyncReplicaLog
Notes:
This file does not decide conflicts. It only decides timeout status.
Common errors:
Using local datetime strings, mixing seconds and milliseconds, or hardcoding timeout values.
"""

from __future__ import annotations

import os
import time

from ..internal_errors import DistributedTimeoutError


def now_epoch_ms() -> int:
    """Return the current UTC-based epoch timestamp in milliseconds."""
    return int(time.time() * 1000)


def get_distributed_timeout_seconds() -> int:
    """
    Read the official distributed timeout from environment with a safe default.
    """
    raw_value = os.getenv("DISTRIBUTED_TIMEOUT_SECONDS", "10")
    try:
        parsed = int(raw_value)
        return parsed if parsed > 0 else 10
    except ValueError:
        return 10


def get_distributed_timeout_ms(timeout_seconds: int | None = None) -> int:
    """
    Convert timeout seconds to milliseconds.
    """
    effective_seconds = timeout_seconds or get_distributed_timeout_seconds()
    return effective_seconds * 1000


def elapsed_ms_since(start_physical_timestamp_ms: int, current_timestamp_ms: int | None = None) -> int:
    """
    Return elapsed milliseconds since the given start timestamp.
    """
    current = current_timestamp_ms if current_timestamp_ms is not None else now_epoch_ms()
    elapsed = current - start_physical_timestamp_ms
    return elapsed if elapsed >= 0 else 0


def is_timeout_exceeded(
    start_physical_timestamp_ms: int,
    current_timestamp_ms: int | None = None,
    timeout_seconds: int | None = None,
) -> bool:
    """
    Return True when the elapsed time is greater than the configured timeout.
    """
    elapsed = elapsed_ms_since(
        start_physical_timestamp_ms=start_physical_timestamp_ms,
        current_timestamp_ms=current_timestamp_ms,
    )
    timeout_ms = get_distributed_timeout_ms(timeout_seconds=timeout_seconds)
    return elapsed > timeout_ms


def get_remaining_timeout_ms(
    start_physical_timestamp_ms: int,
    current_timestamp_ms: int | None = None,
    timeout_seconds: int | None = None,
) -> int:
    """
    Return the remaining milliseconds before timeout reaches zero.
    """
    elapsed = elapsed_ms_since(
        start_physical_timestamp_ms=start_physical_timestamp_ms,
        current_timestamp_ms=current_timestamp_ms,
    )
    timeout_ms = get_distributed_timeout_ms(timeout_seconds=timeout_seconds)
    remaining = timeout_ms - elapsed
    return remaining if remaining > 0 else 0


def require_not_timed_out(
    start_physical_timestamp_ms: int,
    current_timestamp_ms: int | None = None,
    timeout_seconds: int | None = None,
    context_message: str = "Distributed validation timed out",
) -> None:
    """
    Raise DistributedTimeoutError if the configured timeout has been exceeded.
    """
    if is_timeout_exceeded(
        start_physical_timestamp_ms=start_physical_timestamp_ms,
        current_timestamp_ms=current_timestamp_ms,
        timeout_seconds=timeout_seconds,
    ):
        raise DistributedTimeoutError(context_message)