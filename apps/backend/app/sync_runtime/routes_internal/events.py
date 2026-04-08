"""
Purpose:
Expose the official internal runtime endpoints for distributed replication, ACK,
REJECT, seat state reads and state rebuild. This file provides a temporary but
functional runtime layer while the rest of the distributed stack is integrated.
Owner:
Persona 4 - sync_runtime
Inputs:
Internal HTTP headers, JSON payloads, seat identifiers and rebuild ranges.
Outputs:
Standard JSON response envelopes containing validated internal contract data.
Dependencies:
datetime
os
fastapi
sync_runtime.constants
sync_runtime.internal_errors
sync_runtime.internal_models
sync_runtime.logging_runtime.distributed_logger
sync_runtime.services.ack_service
sync_runtime.services.reject_service
Config keys used:
NODE_ID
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
This file intentionally keeps an in-memory temporary runtime registry so the
internal contract can be tested before full persistence is wired.
Common errors:
Missing internal headers, targetNodeId mismatch, using null ids instead of empty strings,
or forgetting the standard response envelope.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Header, Query, status

from ..constants import (
    HEADER_NODE_ID,
    HEADER_REQUEST_ID,
    NODE_1,
    REPLICATION_STATUS_RECEIVED,
    REQUEST_ID_PREFIX,
)
from ..internal_errors import (
    AckRegistrationError,
    InvalidInternalRequestError,
    RejectRegistrationError,
    SeatStateReadError,
    StateRebuildError,
)
from ..internal_models import (
    AckRequest,
    RebuildStateRequest,
    RejectRequest,
    ReplicateEventRequest,
    ReplicateEventResponse,
    RebuildStateResponse,
    SeatStateResponse,
)
from ..logging_runtime.distributed_logger import DistributedRuntimeLogger
from ..services.ack_service import AckService
from ..services.reject_service import RejectService

router = APIRouter(tags=["sync-runtime-internal"])

logger = DistributedRuntimeLogger()
ack_service = AckService(logger=logger)
reject_service = RejectService(logger=logger)

# ---------------------------------------------------------------------------
# TEMPORARY IN-MEMORY RUNTIME REGISTRIES
# These exist so internal routes can already work before full persistence wiring.
# ---------------------------------------------------------------------------

_REPLICATED_EVENTS: dict[str, dict[str, Any]] = {}
_SEAT_STATE_INDEX: dict[tuple[str, str], dict[str, Any]] = {}


def _now_epoch_ms() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp() * 1000)


def _current_node_id() -> str:
    return os.getenv("NODE_ID", NODE_1)


def _generate_request_id() -> str:
    date_part = datetime.now(tz=timezone.utc).strftime("%Y%m%d")
    unique_part = str(_now_epoch_ms())[-6:]
    return f"{REQUEST_ID_PREFIX}{date_part}-{unique_part}"


def _resolve_request_id(request_id_header: str | None) -> str:
    return request_id_header.strip() if request_id_header else _generate_request_id()


def _build_meta(*, request_id: str, lamport_time: int, vector_clock: list[int]) -> dict[str, Any]:
    return {
        "requestId": request_id,
        "nodeId": _current_node_id(),
        "physicalTimestamp": _now_epoch_ms(),
        "lamportTime": lamport_time,
        "vectorClock": vector_clock,
    }


def _success_response(
    *,
    message: str,
    data: dict[str, Any],
    request_id: str,
    lamport_time: int,
    vector_clock: list[int],
    http_status: int = status.HTTP_200_OK,
) -> tuple[dict[str, Any], int]:
    body = {
        "success": True,
        "message": message,
        "data": data,
        "meta": _build_meta(
            request_id=request_id,
            lamport_time=lamport_time,
            vector_clock=vector_clock,
        ),
        "errors": [],
    }
    return body, http_status


def _error_response(
    *,
    code: str,
    field: str,
    detail: str,
    request_id: str,
    lamport_time: int = 0,
    vector_clock: list[int] | None = None,
    http_status: int = status.HTTP_400_BAD_REQUEST,
) -> tuple[dict[str, Any], int]:
    body = {
        "success": False,
        "message": detail,
        "data": {},
        "meta": _build_meta(
            request_id=request_id,
            lamport_time=lamport_time,
            vector_clock=vector_clock or [0, 0, 0],
        ),
        "errors": [
            {
                "code": code,
                "field": field,
                "detail": detail,
            }
        ],
    }
    return body, http_status


def _require_internal_headers(
    *,
    x_request_id: str | None,
    x_node_id: str | None,
) -> tuple[str, str]:
    request_id = _resolve_request_id(x_request_id)

    if not x_node_id or not x_node_id.strip():
        raise InvalidInternalRequestError(f"Missing required header {HEADER_NODE_ID}")

    return request_id, x_node_id.strip()


def _store_replicated_event(payload: ReplicateEventRequest) -> None:
    _REPLICATED_EVENTS[payload.distributedEventId] = payload.model_dump()

    seat_key = (payload.flightId, payload.seatId)
    _SEAT_STATE_INDEX[seat_key] = {
        "flightId": payload.flightId,
        "seatId": payload.seatId,
        "seatNumber": payload.seatId,
        "seatState": payload.payloadJson.seatStateAfter,
        "currentPassengerId": payload.passengerId or "",
        "currentReservationId": payload.reservationId or "",
        "currentTicketId": payload.ticketId or "",
        "version": _SEAT_STATE_INDEX.get(seat_key, {}).get("version", 0) + 1,
        "lastStateChangeAt": payload.physicalTimestamp,
        "lastStateChangedByNodeId": payload.originNodeId,
    }


@router.post("/internal/v1/events/replicate")
def replicate_event(
    payload: ReplicateEventRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> tuple[dict[str, Any], int]:
    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != payload.originNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.originNodeId for replicate requests"
            )

        if payload.targetNodeId != _current_node_id():
            raise InvalidInternalRequestError(
                "Replicate request targetNodeId does not match the current node"
            )

        _store_replicated_event(payload)

        logger.log_replicate_received(
            request_id=request_id,
            event_id=payload.distributedEventId,
            origin_node_id=payload.originNodeId,
            target_node_id=payload.targetNodeId,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            details={
                "flightId": payload.flightId,
                "seatId": payload.seatId,
                "eventType": payload.eventType,
            },
        )

        response_model = ReplicateEventResponse(
            distributedEventId=payload.distributedEventId,
            targetNodeId=_current_node_id(),
            replicationStatus=REPLICATION_STATUS_RECEIVED,
        )

        return _success_response(
            message="Distributed event received successfully",
            data=response_model.model_dump(),
            request_id=request_id,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
        )

    except InvalidInternalRequestError as exc:
        return _error_response(
            code=exc.code,
            field="general",
            detail=exc.message,
            request_id=_resolve_request_id(x_request_id),
        )


@router.post("/internal/v1/events/ack")
def register_ack(
    payload: AckRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> tuple[dict[str, Any], int]:
    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != payload.sourceNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.sourceNodeId for ACK requests"
            )

        response_model = ack_service.register_ack(
            payload=payload,
            request_id=request_id,
            local_node_id=_current_node_id(),
        )

        return _success_response(
            message="ACK registered successfully",
            data=response_model.model_dump(),
            request_id=request_id,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
        )

    except (InvalidInternalRequestError, AckRegistrationError) as exc:
        return _error_response(
            code=exc.code,
            field="general",
            detail=exc.message,
            request_id=_resolve_request_id(x_request_id),
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            http_status=status.HTTP_409_CONFLICT,
        )


@router.post("/internal/v1/events/reject")
def register_reject(
    payload: RejectRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> tuple[dict[str, Any], int]:
    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != payload.sourceNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.sourceNodeId for REJECT requests"
            )

        response_model = reject_service.register_reject(
            payload=payload,
            request_id=request_id,
            local_node_id=_current_node_id(),
        )

        return _success_response(
            message="REJECT registered successfully",
            data=response_model.model_dump(),
            request_id=request_id,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
        )

    except (InvalidInternalRequestError, RejectRegistrationError) as exc:
        return _error_response(
            code=exc.code,
            field="general",
            detail=exc.message,
            request_id=_resolve_request_id(x_request_id),
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            http_status=status.HTTP_409_CONFLICT,
        )


@router.get("/internal/v1/seats/{seat_id}/state")
def get_seat_state(
    seat_id: str,
    flight_id: str = Query(..., alias="flightId"),
    requesting_node_id: str = Query(..., alias="requestingNodeId"),
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> tuple[dict[str, Any], int]:
    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != requesting_node_id:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match requestingNodeId for seat state queries"
            )

        seat_key = (flight_id, seat_id)
        seat_payload = _SEAT_STATE_INDEX.get(seat_key)

        if not seat_payload:
            seat_payload = {
                "flightId": flight_id,
                "seatId": seat_id,
                "seatNumber": seat_id,
                "seatState": "AVAILABLE",
                "currentPassengerId": "",
                "currentReservationId": "",
                "currentTicketId": "",
                "version": 0,
                "lastStateChangeAt": 0,
                "lastStateChangedByNodeId": _current_node_id(),
            }

        response_model = SeatStateResponse.model_validate(seat_payload)

        return _success_response(
            message="Seat state obtained successfully",
            data=response_model.model_dump(),
            request_id=request_id,
            lamport_time=0,
            vector_clock=[0, 0, 0],
        )

    except (InvalidInternalRequestError, SeatStateReadError) as exc:
        return _error_response(
            code=exc.code,
            field="seatId",
            detail=exc.message,
            request_id=_resolve_request_id(x_request_id),
        )


@router.post("/internal/v1/state/rebuild")
def rebuild_state(
    payload: RebuildStateRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> tuple[dict[str, Any], int]:
    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != payload.requestedByNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.requestedByNodeId for rebuild requests"
            )

        events_processed = 0
        for event_payload in _REPLICATED_EVENTS.values():
            physical_timestamp = event_payload.get("physicalTimestamp", 0)
            if payload.fromPhysicalTimestamp <= physical_timestamp <= payload.toPhysicalTimestamp:
                events_processed += 1

        response_model = RebuildStateResponse(
            rebuildStatus="COMPLETED",
            eventsProcessed=events_processed,
            physicalTimestamp=_now_epoch_ms(),
        )

        return _success_response(
            message="State rebuild completed successfully",
            data=response_model.model_dump(),
            request_id=request_id,
            lamport_time=0,
            vector_clock=[0, 0, 0],
        )

    except (InvalidInternalRequestError, StateRebuildError) as exc:
        return _error_response(
            code=exc.code,
            field="general",
            detail=exc.message,
            request_id=_resolve_request_id(x_request_id),
        )