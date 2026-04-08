"""
Purpose:
Expose the official internal runtime endpoints for distributed replication, ACK,
REJECT, seat state reads and state rebuild. This version consumes
DistributedOperationService so sync_runtime already uses real sync_logic
components (Lamport, VectorClock, DistributedEvent and conflict resolution).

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
fastapi.responses
sync_runtime.constants
sync_runtime.internal_errors
sync_runtime.internal_models
sync_runtime.logging_runtime.distributed_logger
sync_runtime.clients.node_http_client
sync_runtime.services.ack_service
sync_runtime.services.reject_service
sync_runtime.services.replication_service
sync_runtime.services.distributed_operation_service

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
This file still keeps temporary in-memory registries until backend_data and
backend_business are integrated. The sync logic itself is no longer mocked here.

Common errors:
Missing internal headers, targetNodeId mismatch, using null ids instead of
empty strings, or forgetting the standard response envelope.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Header, Query, status
from fastapi.responses import JSONResponse

from apps.backend.app.sync_logic.distributed_event import DistributedEvent

from ..clients.node_http_client import NodeHttpClient
from ..constants import (
    ACK_REGISTERED_STATUS,
    HEADER_NODE_ID,
    HEADER_REQUEST_ID,
    NODE_1,
    REJECT_REGISTERED_STATUS,
    REPLICATION_STATUS_RECEIVED,
    REQUEST_ID_PREFIX,
)
from ..internal_errors import (
    AckRegistrationError,
    InvalidInternalRequestError,
    RejectRegistrationError,
    SeatStateReadError,
    StateRebuildError,
    SyncRuntimeError,
)
from ..internal_models import (
    AckRequest,
    RebuildStateRequest,
    RebuildStateResponse,
    RejectRequest,
    ReplicateEventRequest,
    ReplicateEventResponse,
    SeatStateResponse,
)
from ..logging_runtime.distributed_logger import DistributedRuntimeLogger
from ..services.ack_service import AckService
from ..services.distributed_operation_service import DistributedOperationService
from ..services.reject_service import RejectService
from ..services.replication_service import ReplicationService

router = APIRouter(tags=["sync-runtime-internal"])

CURRENT_NODE_ID = os.getenv("NODE_ID", NODE_1)

logger = DistributedRuntimeLogger()
ack_service = AckService(logger=logger)
reject_service = RejectService(logger=logger)
replication_service = ReplicationService(logger=logger)
node_http_client = NodeHttpClient()

distributed_operation_service = DistributedOperationService(
    node_id=CURRENT_NODE_ID,
    replication_service=replication_service,
    ack_service=ack_service,
    reject_service=reject_service,
    logger=logger,
)

# ---------------------------------------------------------------------------
# TEMPORARY IN-MEMORY RUNTIME REGISTRIES
# These remain until backend_data / backend_business integration.
# ---------------------------------------------------------------------------

_REPLICATED_EVENTS: dict[str, DistributedEvent] = {}
_LOCAL_EVENT_BY_SEAT: dict[tuple[str, str], DistributedEvent] = {}
_SEAT_STATE_INDEX: dict[tuple[str, str], dict[str, Any]] = {}


def _now_epoch_ms() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp() * 1000)


def _current_node_id() -> str:
    return CURRENT_NODE_ID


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


def _success_body(
    *,
    message: str,
    data: dict[str, Any],
    request_id: str,
    lamport_time: int,
    vector_clock: list[int],
) -> dict[str, Any]:
    return {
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


def _error_body(
    *,
    code: str,
    field: str,
    detail: str,
    request_id: str,
    lamport_time: int = 0,
    vector_clock: list[int] | None = None,
) -> dict[str, Any]:
    return {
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


def _require_internal_headers(
    *,
    x_request_id: str | None,
    x_node_id: str | None,
) -> tuple[str, str]:
    request_id = _resolve_request_id(x_request_id)

    if not x_node_id or not x_node_id.strip():
        raise InvalidInternalRequestError(f"Missing required header {HEADER_NODE_ID}")

    return request_id, x_node_id.strip()


def _find_local_event_for_same_seat(flight_id: str, seat_id: str) -> DistributedEvent | None:
    return _LOCAL_EVENT_BY_SEAT.get((flight_id, seat_id))


def _store_applied_event(event: DistributedEvent) -> None:
    _REPLICATED_EVENTS[event.id] = event

    seat_key = (event.flightId, event.seatId)
    _LOCAL_EVENT_BY_SEAT[seat_key] = event
    _SEAT_STATE_INDEX[seat_key] = {
        "flightId": event.flightId,
        "seatId": event.seatId,
        "seatNumber": event.seatId,
        "seatState": event.payloadJson.get("seatStateAfter", ""),
        "currentPassengerId": event.passengerId or "",
        "currentReservationId": event.reservationId or "",
        "currentTicketId": event.ticketId or "",
        "version": _SEAT_STATE_INDEX.get(seat_key, {}).get("version", 0) + 1,
        "lastStateChangeAt": event.physicalTimestamp,
        "lastStateChangedByNodeId": event.originNodeId,
    }


@router.post("/internal/v1/events/replicate")
def replicate_event(
    payload: ReplicateEventRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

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

        existing_local_event = _find_local_event_for_same_seat(
            payload.flightId,
            payload.seatId,
        )

        evaluation = distributed_operation_service.process_incoming_replicated_event(
            payload=payload,
            request_id=request_id,
            existing_local_event=existing_local_event,
        )

        if evaluation.apply_incoming_event:
            _store_applied_event(evaluation.incoming_event)

        if evaluation.ack_request is not None:
            node_http_client.post_ack(
                payload=evaluation.ack_request,
                request_id=request_id,
                source_node_id=_current_node_id(),
            )
            logger.log_ack_sent(
                request_id=request_id,
                event_id=evaluation.incoming_event.id,
                origin_node_id=_current_node_id(),
                target_node_id=evaluation.incoming_event.originNodeId,
                lamport_time=evaluation.ack_request.lamportTime,
                vector_clock=evaluation.ack_request.vectorClock,
                details={
                    "decision": ACK_REGISTERED_STATUS,
                    "applyIncomingEvent": evaluation.apply_incoming_event,
                },
            )

        if evaluation.reject_request is not None:
            node_http_client.post_reject(
                payload=evaluation.reject_request,
                request_id=request_id,
                source_node_id=_current_node_id(),
            )
            logger.log_reject_sent(
                request_id=request_id,
                event_id=evaluation.incoming_event.id,
                origin_node_id=_current_node_id(),
                target_node_id=evaluation.incoming_event.originNodeId,
                lamport_time=evaluation.reject_request.lamportTime,
                vector_clock=evaluation.reject_request.vectorClock,
                details={
                    "decision": REJECT_REGISTERED_STATUS,
                    "reasonCode": evaluation.reject_request.reasonCode,
                    "reasonDetail": evaluation.reject_request.reasonDetail,
                    "applyIncomingEvent": evaluation.apply_incoming_event,
                },
            )

        response_model = ReplicateEventResponse(
            distributedEventId=payload.distributedEventId,
            targetNodeId=_current_node_id(),
            replicationStatus=REPLICATION_STATUS_RECEIVED,
        )

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="Distributed event received and evaluated successfully",
                data=response_model.model_dump(),
                request_id=request_id,
                lamport_time=evaluation.incoming_event.lamportTime,
                vector_clock=evaluation.incoming_event.vectorClock,
            ),
        )

    except SyncRuntimeError as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_body(
                code=exc.code,
                field="general",
                detail=exc.message,
                request_id=request_id,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR",
                field="general",
                detail=str(exc),
                request_id=request_id,
            ),
        )


@router.post("/internal/v1/events/ack")
def register_ack(
    payload: AckRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != payload.sourceNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.sourceNodeId for ACK requests"
            )

        distributed_operation_service.register_ack_locally(
            payload=payload,
            request_id=request_id,
        )

        response_data = {
            "distributedEventId": payload.distributedEventId,
            "status": ACK_REGISTERED_STATUS,
        }

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="ACK registered successfully",
                data=response_data,
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )

    except (InvalidInternalRequestError, AckRegistrationError, SyncRuntimeError) as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_body(
                code=exc.code,
                field="general",
                detail=exc.message,
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR",
                field="general",
                detail=str(exc),
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )


@router.post("/internal/v1/events/reject")
def register_reject(
    payload: RejectRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id,
            x_node_id=x_node_id,
        )

        if source_node_id != payload.sourceNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.sourceNodeId for REJECT requests"
            )

        distributed_operation_service.register_reject_locally(
            payload=payload,
            request_id=request_id,
        )

        response_data = {
            "distributedEventId": payload.distributedEventId,
            "status": REJECT_REGISTERED_STATUS,
        }

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="REJECT registered successfully",
                data=response_data,
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )

    except (InvalidInternalRequestError, RejectRegistrationError, SyncRuntimeError) as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_body(
                code=exc.code,
                field="general",
                detail=exc.message,
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR",
                field="general",
                detail=str(exc),
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )


@router.get("/internal/v1/seats/{seat_id}/state")
def get_seat_state(
    seat_id: str,
    flight_id: str = Query(..., alias="flightId"),
    requesting_node_id: str = Query(..., alias="requestingNodeId"),
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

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

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="Seat state obtained successfully",
                data=response_model.model_dump(),
                request_id=request_id,
                lamport_time=0,
                vector_clock=[0, 0, 0],
            ),
        )

    except (InvalidInternalRequestError, SeatStateReadError) as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=_error_body(
                code=exc.code,
                field="seatId",
                detail=exc.message,
                request_id=request_id,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR",
                field="general",
                detail=str(exc),
                request_id=request_id,
            ),
        )


@router.post("/internal/v1/state/rebuild")
def rebuild_state(
    payload: RebuildStateRequest,
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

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
        for event in _REPLICATED_EVENTS.values():
            if payload.fromPhysicalTimestamp <= event.physicalTimestamp <= payload.toPhysicalTimestamp:
                events_processed += 1

        response_model = RebuildStateResponse(
            rebuildStatus="COMPLETED",
            eventsProcessed=events_processed,
            physicalTimestamp=_now_epoch_ms(),
        )

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="State rebuild completed successfully",
                data=response_model.model_dump(),
                request_id=request_id,
                lamport_time=0,
                vector_clock=[0, 0, 0],
            ),
        )

    except (InvalidInternalRequestError, StateRebuildError) as exc:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=_error_body(
                code=exc.code,
                field="general",
                detail=exc.message,
                request_id=request_id,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR",
                field="general",
                detail=str(exc),
                request_id=request_id,
            ),
        )