"""
Purpose:
Define internal constants used by the sync_runtime module, including internal
endpoint paths, node headers, distributed decisions, replication statuses,
and common runtime values aligned with the internal contracts.
Owner:
Persona 4 - sync_runtime
Inputs:
Configuration values read at runtime from app settings and internal requests.
Outputs:
Named constants reused by routes, services, clients, timeout handling and logs.
Dependencies:
None.
Config keys used:
DISTRIBUTED_TIMEOUT_SECONDS
REFUND_PROPAGATION_DELAY_MINUTES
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
Ticket
Notes:
This file must not contain business rules or conflict resolution logic.
Common errors:
Duplicating string literals in services or routes instead of importing constants.
"""

from typing import Final

# ---------------------------------------------------------------------------
# OFFICIAL NODE IDENTIFIERS
# ---------------------------------------------------------------------------

NODE_1: Final[str] = "NODE_1"
NODE_2: Final[str] = "NODE_2"
NODE_3: Final[str] = "NODE_3"

VALID_NODE_IDS: Final[tuple[str, str, str]] = (NODE_1, NODE_2, NODE_3)

NODE_ORDER: Final[dict[str, int]] = {
    NODE_1: 1,
    NODE_2: 2,
    NODE_3: 3,
}

# ---------------------------------------------------------------------------
# INTERNAL HEADERS
# ---------------------------------------------------------------------------

HEADER_REQUEST_ID: Final[str] = "X-Request-Id"
HEADER_NODE_ID: Final[str] = "X-Node-Id"

# ---------------------------------------------------------------------------
# INTERNAL ENDPOINT PATHS
# ---------------------------------------------------------------------------

INTERNAL_REPLICATE_PATH: Final[str] = "/internal/v1/events/replicate"
INTERNAL_ACK_PATH: Final[str] = "/internal/v1/events/ack"
INTERNAL_REJECT_PATH: Final[str] = "/internal/v1/events/reject"
INTERNAL_SEAT_STATE_PATH_TEMPLATE: Final[str] = "/internal/v1/seats/{seatId}/state"
INTERNAL_STATE_REBUILD_PATH: Final[str] = "/internal/v1/state/rebuild"

# ---------------------------------------------------------------------------
# DECISIONS
# ---------------------------------------------------------------------------

DECISION_ACK: Final[str] = "ACK"
DECISION_REJECT: Final[str] = "REJECT"

VALID_DECISIONS: Final[tuple[str, str]] = (
    DECISION_ACK,
    DECISION_REJECT,
)

# ---------------------------------------------------------------------------
# REPLICATION STATUS VALUES
# ---------------------------------------------------------------------------

REPLICATION_STATUS_PENDING: Final[str] = "PENDING"
REPLICATION_STATUS_SENT: Final[str] = "SENT"
REPLICATION_STATUS_RECEIVED: Final[str] = "RECEIVED"
REPLICATION_STATUS_APPLIED: Final[str] = "APPLIED_REMOTE"
REPLICATION_STATUS_FAILED: Final[str] = "FAILED"
REPLICATION_STATUS_RETRYING: Final[str] = "RETRYING"

VALID_REPLICATION_STATUSES: Final[tuple[str, ...]] = (
    REPLICATION_STATUS_PENDING,
    REPLICATION_STATUS_SENT,
    REPLICATION_STATUS_RECEIVED,
    REPLICATION_STATUS_APPLIED,
    REPLICATION_STATUS_FAILED,
    REPLICATION_STATUS_RETRYING,
)

# ---------------------------------------------------------------------------
# INTERNAL RESPONSE STATUS VALUES
# ---------------------------------------------------------------------------

ACK_REGISTERED_STATUS: Final[str] = "ACK_REGISTERED"
REJECT_REGISTERED_STATUS: Final[str] = "REJECT_REGISTERED"
REBUILD_COMPLETED_STATUS: Final[str] = "COMPLETED"

# ---------------------------------------------------------------------------
# OFFICIAL EVENT TYPES USED BY INTERNAL RUNTIME
# ---------------------------------------------------------------------------

EVENT_TYPE_SEAT_RESERVED: Final[str] = "SEAT_RESERVED"
EVENT_TYPE_SEAT_SOLD: Final[str] = "SEAT_SOLD"
EVENT_TYPE_RESERVATION_CANCELLED: Final[str] = "RESERVATION_CANCELLED"
EVENT_TYPE_TICKET_REFUND_REQUESTED: Final[str] = "TICKET_REFUND_REQUESTED"
EVENT_TYPE_TICKET_REFUNDED: Final[str] = "TICKET_REFUNDED"
EVENT_TYPE_FLIGHT_STATUS_UPDATED: Final[str] = "FLIGHT_STATUS_UPDATED"
EVENT_TYPE_PASSENGER_CREATED: Final[str] = "PASSENGER_CREATED"

VALID_EVENT_TYPES: Final[tuple[str, ...]] = (
    EVENT_TYPE_SEAT_RESERVED,
    EVENT_TYPE_SEAT_SOLD,
    EVENT_TYPE_RESERVATION_CANCELLED,
    EVENT_TYPE_TICKET_REFUND_REQUESTED,
    EVENT_TYPE_TICKET_REFUNDED,
    EVENT_TYPE_FLIGHT_STATUS_UPDATED,
    EVENT_TYPE_PASSENGER_CREATED,
)

# ---------------------------------------------------------------------------
# ENTITY TYPES
# ---------------------------------------------------------------------------

ENTITY_TYPE_SEAT: Final[str] = "Seat"
ENTITY_TYPE_RESERVATION: Final[str] = "Reservation"
ENTITY_TYPE_TICKET: Final[str] = "Ticket"
ENTITY_TYPE_FLIGHT: Final[str] = "Flight"
ENTITY_TYPE_PASSENGER: Final[str] = "Passenger"

# ---------------------------------------------------------------------------
# OFFICIAL SEAT STATES NEEDED BY RUNTIME
# ---------------------------------------------------------------------------

SEAT_STATE_AVAILABLE: Final[str] = "AVAILABLE"
SEAT_STATE_RESERVED: Final[str] = "RESERVED"
SEAT_STATE_SOLD: Final[str] = "SOLD"
SEAT_STATE_CANCELLED_RESERVATION: Final[str] = "CANCELLED_RESERVATION"
SEAT_STATE_REFUND_PENDING: Final[str] = "REFUND_PENDING"
SEAT_STATE_REFUNDED_AVAILABLE: Final[str] = "REFUNDED_AVAILABLE"

BLOCKING_SEAT_STATES: Final[tuple[str, ...]] = (
    SEAT_STATE_RESERVED,
    SEAT_STATE_SOLD,
    SEAT_STATE_REFUND_PENDING,
)

# ---------------------------------------------------------------------------
# TICKET STATES NEEDED BY RUNTIME
# ---------------------------------------------------------------------------

TICKET_STATUS_PAID: Final[str] = "PAID"
TICKET_STATUS_REFUND_PENDING: Final[str] = "REFUND_PENDING"
TICKET_STATUS_REFUNDED: Final[str] = "REFUNDED"

# ---------------------------------------------------------------------------
# REQUEST ID
# ---------------------------------------------------------------------------

REQUEST_ID_PREFIX: Final[str] = "REQ-"

# ---------------------------------------------------------------------------
# LOG EVENT NAMES
# ---------------------------------------------------------------------------

LOG_EVENT_REPLICATE_SENT: Final[str] = "REPLICATE_SENT"
LOG_EVENT_REPLICATE_RECEIVED: Final[str] = "REPLICATE_RECEIVED"
LOG_EVENT_ACK_SENT: Final[str] = "ACK_SENT"
LOG_EVENT_ACK_RECEIVED: Final[str] = "ACK_RECEIVED"
LOG_EVENT_REJECT_SENT: Final[str] = "REJECT_SENT"
LOG_EVENT_REJECT_RECEIVED: Final[str] = "REJECT_RECEIVED"
LOG_EVENT_TIMEOUT: Final[str] = "DISTRIBUTED_TIMEOUT"
LOG_EVENT_OPERATION_CONFIRMED: Final[str] = "DISTRIBUTED_OPERATION_CONFIRMED"
LOG_EVENT_OPERATION_REVERTED: Final[str] = "DISTRIBUTED_OPERATION_REVERTED"
LOG_EVENT_REFUND_EVENTUAL_SCHEDULED: Final[str] = "REFUND_EVENTUAL_SCHEDULED"
LOG_EVENT_REFUND_EVENTUAL_APPLIED: Final[str] = "REFUND_EVENTUAL_APPLIED"

# ---------------------------------------------------------------------------
# DEFAULT RUNTIME VALUES
# ---------------------------------------------------------------------------

VECTOR_CLOCK_SIZE: Final[int] = 3
DEFAULT_HTTP_TIMEOUT_SECONDS: Final[int] = 10