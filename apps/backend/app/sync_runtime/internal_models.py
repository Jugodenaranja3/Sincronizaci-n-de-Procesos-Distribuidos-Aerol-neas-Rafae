"""
Purpose:
Define Pydantic models for the internal sync_runtime contracts used by
replication, ACK, REJECT, seat state reads and state rebuild operations.
Owner:
Persona 4 - sync_runtime
Inputs:
Internal HTTP request payloads, query parameters and service-generated data.
Outputs:
Validated request and response models aligned with the internal API contracts.
Dependencies:
pydantic
sync_runtime.constants
Config keys used:
None directly.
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
These models represent the internal contract bodies, not the outer standard
response envelope.
Common errors:
Sending vectorClock with invalid length, using null instead of empty strings
for optional ids, or using an invalid node identifier.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .constants import (
    ACK_REGISTERED_STATUS,
    DECISION_ACK,
    DECISION_REJECT,
    REBUILD_COMPLETED_STATUS,
    REJECT_REGISTERED_STATUS,
    VALID_EVENT_TYPES,
    VALID_NODE_IDS,
    VECTOR_CLOCK_SIZE,
)


class SyncRuntimeBaseModel(BaseModel):
    """Base model with strict field validation for internal runtime contracts."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


class VectorClockMixin(SyncRuntimeBaseModel):
    """Reusable validator for vectorClock fields."""

    vectorClock: list[int] = Field(
        ...,
        description="Vector clock with exactly 3 integer positions.",
        min_length=VECTOR_CLOCK_SIZE,
        max_length=VECTOR_CLOCK_SIZE,
    )

    @field_validator("vectorClock")
    @classmethod
    def validate_vector_clock(cls, value: list[int]) -> list[int]:
        if len(value) != VECTOR_CLOCK_SIZE:
            raise ValueError("vectorClock must contain exactly 3 integers")
        if any(not isinstance(item, int) for item in value):
            raise ValueError("vectorClock must contain only integers")
        if any(item < 0 for item in value):
            raise ValueError("vectorClock values must be non-negative")
        return value


class InternalPayloadJson(SyncRuntimeBaseModel):
    """Payload content replicated between nodes."""

    operation: str = Field(..., description="Business operation name, e.g. RESERVE_SEAT")
    seatStateBefore: str = Field(..., description="Seat state before the operation")
    seatStateAfter: str = Field(..., description="Seat state after the operation")


class ReplicateEventRequest(VectorClockMixin):
    """Request body for POST /internal/v1/events/replicate."""

    distributedEventId: str = Field(..., min_length=1)
    eventType: str = Field(..., min_length=1)
    entityType: str = Field(..., min_length=1)
    entityId: str = Field(..., min_length=1)
    flightId: str = Field(..., min_length=1)
    seatId: str = Field(..., min_length=1)
    reservationId: str = Field(default="")
    ticketId: str = Field(default="")
    passengerId: str = Field(default="")
    originNodeId: str = Field(..., min_length=1)
    targetNodeId: str = Field(..., min_length=1)
    lamportTime: int = Field(..., ge=0)
    physicalTimestamp: int = Field(..., ge=0)
    payloadJson: InternalPayloadJson

    @field_validator("eventType")
    @classmethod
    def validate_event_type(cls, value: str) -> str:
        if value not in VALID_EVENT_TYPES:
            raise ValueError(f"eventType must be one of: {', '.join(VALID_EVENT_TYPES)}")
        return value

    @field_validator("originNodeId", "targetNodeId")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        if value not in VALID_NODE_IDS:
            raise ValueError(f"nodeId must be one of: {', '.join(VALID_NODE_IDS)}")
        return value

    @field_validator("reservationId", "ticketId", "passengerId")
    @classmethod
    def normalize_empty_id(cls, value: str) -> str:
        return value or ""


class ReplicateEventResponse(SyncRuntimeBaseModel):
    """Response data for POST /internal/v1/events/replicate."""

    distributedEventId: str = Field(..., min_length=1)
    targetNodeId: str = Field(..., min_length=1)
    replicationStatus: str = Field(..., min_length=1)

    @field_validator("targetNodeId")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        if value not in VALID_NODE_IDS:
            raise ValueError(f"targetNodeId must be one of: {', '.join(VALID_NODE_IDS)}")
        return value


class AckRequest(VectorClockMixin):
    """Request body for POST /internal/v1/events/ack."""

    distributedEventId: str = Field(..., min_length=1)
    sourceNodeId: str = Field(..., min_length=1)
    targetNodeId: str = Field(..., min_length=1)
    decision: Literal["ACK"] = Field(default=DECISION_ACK)
    lamportTime: int = Field(..., ge=0)
    physicalTimestamp: int = Field(..., ge=0)

    @field_validator("sourceNodeId", "targetNodeId")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        if value not in VALID_NODE_IDS:
            raise ValueError(f"nodeId must be one of: {', '.join(VALID_NODE_IDS)}")
        return value


class AckResponse(SyncRuntimeBaseModel):
    """Response data for POST /internal/v1/events/ack."""

    distributedEventId: str = Field(..., min_length=1)
    status: Literal["ACK_REGISTERED"] = Field(default=ACK_REGISTERED_STATUS)


class RejectRequest(VectorClockMixin):
    """Request body for POST /internal/v1/events/reject."""

    distributedEventId: str = Field(..., min_length=1)
    sourceNodeId: str = Field(..., min_length=1)
    targetNodeId: str = Field(..., min_length=1)
    decision: Literal["REJECT"] = Field(default=DECISION_REJECT)
    reasonCode: str = Field(..., min_length=1)
    reasonDetail: str = Field(..., min_length=1)
    lamportTime: int = Field(..., ge=0)
    physicalTimestamp: int = Field(..., ge=0)

    @field_validator("sourceNodeId", "targetNodeId")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        if value not in VALID_NODE_IDS:
            raise ValueError(f"nodeId must be one of: {', '.join(VALID_NODE_IDS)}")
        return value


class RejectResponse(SyncRuntimeBaseModel):
    """Response data for POST /internal/v1/events/reject."""

    distributedEventId: str = Field(..., min_length=1)
    status: Literal["REJECT_REGISTERED"] = Field(default=REJECT_REGISTERED_STATUS)


class SeatStateResponse(SyncRuntimeBaseModel):
    """Response data for GET /internal/v1/seats/{seatId}/state."""

    flightId: str = Field(..., min_length=1)
    seatId: str = Field(..., min_length=1)
    seatNumber: str = Field(..., min_length=1)
    seatState: str = Field(..., min_length=1)
    currentPassengerId: str = Field(default="")
    currentReservationId: str = Field(default="")
    currentTicketId: str = Field(default="")
    version: int = Field(..., ge=0)
    lastStateChangeAt: int = Field(..., ge=0)
    lastStateChangedByNodeId: str = Field(..., min_length=1)

    @field_validator("lastStateChangedByNodeId")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        if value not in VALID_NODE_IDS:
            raise ValueError(f"lastStateChangedByNodeId must be one of: {', '.join(VALID_NODE_IDS)}")
        return value

    @field_validator("currentPassengerId", "currentReservationId", "currentTicketId")
    @classmethod
    def normalize_empty_id(cls, value: str) -> str:
        return value or ""


class RebuildStateRequest(SyncRuntimeBaseModel):
    """Request body for POST /internal/v1/state/rebuild."""

    requestedByNodeId: str = Field(..., min_length=1)
    fromPhysicalTimestamp: int = Field(..., ge=0)
    toPhysicalTimestamp: int = Field(..., ge=0)

    @field_validator("requestedByNodeId")
    @classmethod
    def validate_node_id(cls, value: str) -> str:
        if value not in VALID_NODE_IDS:
            raise ValueError(f"requestedByNodeId must be one of: {', '.join(VALID_NODE_IDS)}")
        return value

    @field_validator("toPhysicalTimestamp")
    @classmethod
    def validate_range(cls, value: int, info: Any) -> int:
        from_ts = info.data.get("fromPhysicalTimestamp")
        if from_ts is not None and value < from_ts:
            raise ValueError("toPhysicalTimestamp must be greater than or equal to fromPhysicalTimestamp")
        return value


class RebuildStateResponse(SyncRuntimeBaseModel):
    """Response data for POST /internal/v1/state/rebuild."""

    rebuildStatus: Literal["COMPLETED"] = Field(default=REBUILD_COMPLETED_STATUS)
    eventsProcessed: int = Field(..., ge=0)
    physicalTimestamp: int = Field(..., ge=0)