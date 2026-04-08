"""
Purpose:
Define custom exceptions used by the sync_runtime module for replication,
timeouts, invalid internal requests, remote node failures and runtime-level
distributed operation errors.
Owner:
Persona 4 - sync_runtime
Inputs:
Raised from services, clients, routes and timeout handlers.
Outputs:
Structured runtime exceptions that can later be mapped to API responses or logs.
Dependencies:
None.
Config keys used:
DISTRIBUTED_TIMEOUT_SECONDS
Related endpoints:
POST /internal/v1/events/replicate
POST /internal/v1/events/ack
POST /internal/v1/events/reject
GET /internal/v1/seats/{seatId}/state
POST /internal/v1/state/rebuild
Related entities:
DistributedEvent
SyncReplicaLog
Seat
Notes:
Keep these errors focused on sync_runtime responsibilities only.
Common errors:
Using generic Exception instead of a specific runtime error class.
"""


class SyncRuntimeError(Exception):
    """Base exception for all sync_runtime errors."""

    def __init__(self, message: str, code: str = "SYNC_RUNTIME_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class InvalidInternalRequestError(SyncRuntimeError):
    """Raised when an internal request is malformed or contract-breaking."""

    def __init__(self, message: str = "Invalid internal request payload") -> None:
        super().__init__(message=message, code="INVALID_INTERNAL_REQUEST")


class ReplicationError(SyncRuntimeError):
    """Raised when a distributed event cannot be replicated correctly."""

    def __init__(self, message: str = "Replication failed") -> None:
        super().__init__(message=message, code="REPLICATION_FAILED")


class RemoteNodeUnavailableError(SyncRuntimeError):
    """Raised when a target node is not reachable or not responding."""

    def __init__(self, message: str = "Remote node unavailable") -> None:
        super().__init__(message=message, code="REMOTE_NODE_UNAVAILABLE")


class DistributedTimeoutError(SyncRuntimeError):
    """Raised when distributed validation exceeds the configured timeout."""

    def __init__(self, message: str = "Distributed operation timed out") -> None:
        super().__init__(message=message, code="DISTRIBUTED_TIMEOUT")


class AckRegistrationError(SyncRuntimeError):
    """Raised when an ACK cannot be registered or processed."""

    def __init__(self, message: str = "ACK registration failed") -> None:
        super().__init__(message=message, code="ACK_REGISTRATION_FAILED")


class RejectRegistrationError(SyncRuntimeError):
    """Raised when a REJECT cannot be registered or processed."""

    def __init__(self, message: str = "REJECT registration failed") -> None:
        super().__init__(message=message, code="REJECT_REGISTRATION_FAILED")


class SeatStateReadError(SyncRuntimeError):
    """Raised when the current state of a seat cannot be obtained."""

    def __init__(self, message: str = "Seat state read failed") -> None:
        super().__init__(message=message, code="SEAT_STATE_READ_FAILED")


class StateRebuildError(SyncRuntimeError):
    """Raised when state rebuild cannot be completed."""

    def __init__(self, message: str = "State rebuild failed") -> None:
        super().__init__(message=message, code="STATE_REBUILD_FAILED")


class RefundRuntimeError(SyncRuntimeError):
    """Raised when refund runtime execution fails."""

    def __init__(self, message: str = "Refund runtime operation failed") -> None:
        super().__init__(message=message, code="REFUND_RUNTIME_FAILED")


class DistributedOperationAbortError(SyncRuntimeError):
    """Raised when a distributed operation must be reverted or aborted."""

    def __init__(self, message: str = "Distributed operation aborted") -> None:
        super().__init__(message=message, code="DISTRIBUTED_OPERATION_ABORTED")