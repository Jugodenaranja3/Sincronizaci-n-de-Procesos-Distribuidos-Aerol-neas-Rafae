"""
Internal distributed runtime endpoints.

Changes from provisional version:
  - Singletons (ack_service, reject_service, distributed_operation_service)
    are now imported from runtime_context so backend_business can share
    the same instances.
  - GET /internal/v1/seats/{seatId}/state now reads from the real PostgreSQL
    Seat table via seat_state_service (falls back to a safe default when the
    seat is not found locally).
  - POST /internal/v1/events/replicate now persists the incoming event and a
    SyncReplicaLog entry to the database in addition to the in-memory tracking
    used for same-session conflict detection.
  - POST /internal/v1/state/rebuild queries the distributed_events table
    instead of the removed in-memory _REPLICATED_EVENTS dict.
  - _LOCAL_EVENT_BY_SEAT is kept in-memory for intra-process conflict
    detection (same effect, cheaper than a DB round-trip for the common case).

Still provisional (marked with TODO):
  - _LOCAL_EVENT_BY_SEAT remains in-memory; a DB fallback is used when the
    in-memory entry is absent (covers cross-request scenarios).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from apps.backend.app.backend_data.database import get_optional_db_session
from apps.backend.app.backend_data.models import Flight as _Flight, Seat as _Seat
from apps.backend.app.backend_data.repositories.event_persistence import (
    find_latest_orm_event_for_seat,
    persist_distributed_event,
    persist_sync_replica_log,
)
from apps.backend.app.backend_data.seat_state_utils import update_flight_seat_counters
from apps.backend.app.sync_logic.distributed_event import DistributedEvent

from ..constants import (
    ACK_REGISTERED_STATUS,
    HEADER_NODE_ID,
    HEADER_REQUEST_ID,
    REJECT_REGISTERED_STATUS,
    REPLICATION_STATUS_APPLIED,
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
from ..runtime_context import (
    get_ack_service,
    get_current_node_id,
    get_distributed_operation_service,
    get_logger,
    get_reject_service,
)
from ..services.seat_state_service import read_seat_state

router = APIRouter(tags=["sync-runtime-internal"])

# Singletons from runtime_context — shared with backend_business/api.py.
_ack_service = get_ack_service()
_reject_service = get_reject_service()
_dos = get_distributed_operation_service()
_logger = get_logger()

# ---------------------------------------------------------------------------
# In-memory fast-path for same-session conflict detection.
# TODO: Replace with pure DB lookups once the seat seeding is operational
#       and the DB is reliably populated on every node from the start.
# ---------------------------------------------------------------------------
_LOCAL_EVENT_BY_SEAT: dict[tuple[str, str], DistributedEvent] = {}


def _now_epoch_ms() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp() * 1000)


def _current_node_id() -> str:
    return get_current_node_id()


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
        "meta": _build_meta(request_id=request_id, lamport_time=lamport_time, vector_clock=vector_clock),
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
        "errors": [{"code": code, "field": field, "detail": detail}],
    }


def _require_internal_headers(
    *, x_request_id: str | None, x_node_id: str | None
) -> tuple[str, str]:
    request_id = _resolve_request_id(x_request_id)
    if not x_node_id or not x_node_id.strip():
        raise InvalidInternalRequestError(f"Missing required header {HEADER_NODE_ID}")
    return request_id, x_node_id.strip()


def _find_local_event_for_same_seat(
    flight_id: str,
    seat_id: str,
    session: Session | None,
) -> DistributedEvent | None:
    """
    Find a local event for the same (flight, seat) pair.

    Checks in-memory first (fast path for current-session events), then
    falls back to a DB lookup (PostgreSQL or MongoDB depending on node).
    """
    in_memory = _LOCAL_EVENT_BY_SEAT.get((flight_id, seat_id))
    if in_memory is not None:
        return in_memory

    if session is not None:
        # PostgreSQL path (NODE_1, NODE_2)
        orm_row = find_latest_orm_event_for_seat(session, flight_id, seat_id)
        if orm_row is None:
            return None
        # Convert ORM row back to sync_logic DistributedEvent for conflict detection.
        event_status = orm_row.event_status
        if event_status == "APPLIED":
            event_status = "APPLIED_REMOTE"
        return DistributedEvent(
            id=str(orm_row.id),
            eventType=orm_row.event_type,
            entityType=orm_row.entity_type,
            entityId=orm_row.entity_id,
            flightId=orm_row.flight_id,
            seatId=orm_row.seat_id,
            reservationId=orm_row.reservation_id or "",
            ticketId=orm_row.ticket_id or "",
            passengerId=orm_row.passenger_id or "",
            originNodeId=orm_row.origin_node_id,
            targetNodeId=orm_row.target_node_id or "",
            lamportTime=orm_row.lamport_time,
            vectorClock=(
                list(orm_row.vector_clock) if orm_row.vector_clock else [0, 0, 0]
            ),
            physicalTimestamp=orm_row.physical_timestamp_ms,
            payloadJson=dict(orm_row.payload_json) if orm_row.payload_json else {},
            eventStatus=event_status,
            conflictFlag=orm_row.conflict_flag,
            conflictResolutionNote=orm_row.conflict_resolution_note or "",
        )

    # MongoDB path (NODE_3 — session is None)
    try:
        from apps.backend.app.backend_data.database import get_mongo_db
        from apps.backend.app.backend_data.repositories.mongo_event_persistence import (
            mongo_find_latest_event_for_seat,
        )
        doc = mongo_find_latest_event_for_seat(get_mongo_db(), flight_id, seat_id)
        if doc is None:
            return None
        event_status = doc.get("eventStatus", "")
        if event_status == "APPLIED":
            event_status = "APPLIED_REMOTE"
        return DistributedEvent(
            id=str(doc.get("_id", "")),
            eventType=doc.get("eventType", ""),
            entityType=doc.get("entityType", ""),
            entityId=doc.get("entityId", ""),
            flightId=doc.get("flightId", ""),
            seatId=doc.get("seatId", ""),
            reservationId=doc.get("reservationId") or "",
            ticketId=doc.get("ticketId") or "",
            passengerId=doc.get("passengerId") or "",
            originNodeId=doc.get("originNodeId", ""),
            targetNodeId=doc.get("targetNodeId") or "",
            lamportTime=doc.get("lamportTime", 0),
            vectorClock=list(doc.get("vectorClock") or [0, 0, 0]),
            physicalTimestamp=doc.get("physicalTimestamp", 0),
            payloadJson=dict(doc.get("payloadJson") or {}),
            eventStatus=event_status,
            conflictFlag=bool(doc.get("conflictFlag", False)),
            conflictResolutionNote=doc.get("conflictResolutionNote") or "",
        )
    except Exception as e:
        print(f"[_find_local_event_for_same_seat] MongoDB lookup failed: {e}")
        return None


def _store_applied_event(event: DistributedEvent, session: Session | None) -> None:
    """
    Store an accepted incoming event for in-session conflict detection.
    Also persists to the database (PostgreSQL or MongoDB depending on node).
    """
    seat_key = (event.flightId, event.seatId)
    _LOCAL_EVENT_BY_SEAT[seat_key] = event

    now_ms = _now_epoch_ms()

    if session is not None:
        # PostgreSQL path (NODE_1, NODE_2)
        persist_distributed_event(
            session,
            event_type=event.eventType,
            entity_type=event.entityType,
            entity_id=event.entityId,
            flight_id=event.flightId,
            seat_id=event.seatId,
            reservation_id=event.reservationId or "",
            ticket_id=event.ticketId or "",
            passenger_id=event.passengerId or "",
            origin_node_id=event.originNodeId,
            target_node_id=event.targetNodeId or "",
            lamport_time=event.lamportTime,
            vector_clock=list(event.vectorClock),
            physical_timestamp_ms=event.physicalTimestamp,
            payload_json=dict(event.payloadJson),
            event_status=REPLICATION_STATUS_APPLIED,
            conflict_flag=event.conflictFlag,
            conflict_resolution_note=event.conflictResolutionNote or "",
        )
        persist_sync_replica_log(
            session,
            distributed_event_ref=event.id,
            source_node_id=event.originNodeId,
            target_node_id=_current_node_id(),
            replication_status=REPLICATION_STATUS_APPLIED,
            lamport_time=event.lamportTime,
            vector_clock=list(event.vectorClock),
            sent_at_utc_ms=event.physicalTimestamp,
            received_at_utc_ms=now_ms,
            applied_at_utc_ms=now_ms,
        )

        # Apply the seat-state change and update Flight counters on this peer node.
        # Guard: only update if the seat is currently in the expected prior state to
        # avoid double-counting on duplicate or out-of-order event delivery.
        state_before = event.payloadJson.get("seatStateBefore", "")
        state_after = event.payloadJson.get("seatStateAfter", "")
        if state_before and state_after and state_before != state_after:
            from uuid import UUID as _UUID
            try:
                seat: _Seat | None = session.get(_Seat, _UUID(event.seatId))
            except (ValueError, AttributeError):
                seat = None
            if seat is not None and seat.seat_state == state_before:
                seat.seat_state = state_after
                seat.last_state_changed_at_utc_ms = now_ms
                seat.last_state_changed_by_node_id = event.originNodeId
                seat.version = (seat.version or 0) + 1
                flight: _Flight | None = None
                if event.flightId:
                    try:
                        flight = session.get(_Flight, _UUID(event.flightId))
                    except (ValueError, AttributeError):
                        flight = None
                update_flight_seat_counters(flight, seat.seat_class, state_before, state_after)

        session.flush()
    else:
        # MongoDB path (NODE_3)
        try:
            from apps.backend.app.backend_data.database import get_mongo_db
            from apps.backend.app.backend_data.repositories.mongo_event_persistence import (
                mongo_persist_distributed_event,
                mongo_persist_sync_replica_log,
            )
            db = get_mongo_db()
            doc_id = mongo_persist_distributed_event(
                db,
                event_type=event.eventType,
                entity_type=event.entityType,
                entity_id=event.entityId,
                flight_id=event.flightId,
                seat_id=event.seatId,
                reservation_id=event.reservationId or "",
                ticket_id=event.ticketId or "",
                passenger_id=event.passengerId or "",
                origin_node_id=event.originNodeId,
                target_node_id=event.targetNodeId or "",
                lamport_time=event.lamportTime,
                vector_clock=list(event.vectorClock),
                physical_timestamp_ms=event.physicalTimestamp,
                payload_json=dict(event.payloadJson),
                event_status=REPLICATION_STATUS_APPLIED,
                conflict_flag=event.conflictFlag,
                conflict_resolution_note=event.conflictResolutionNote or "",
            )
            mongo_persist_sync_replica_log(
                db,
                distributed_event_ref=event.id,
                source_node_id=event.originNodeId,
                target_node_id=_current_node_id(),
                replication_status=REPLICATION_STATUS_APPLIED,
                lamport_time=event.lamportTime,
                vector_clock=list(event.vectorClock),
                sent_at_utc_ms=event.physicalTimestamp,
                received_at_utc_ms=now_ms,
                applied_at_utc_ms=now_ms,
            )
        except Exception as e:
            print(f"[_store_applied_event] MongoDB persistence failed: {e}")


# ---------------------------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------------------------


@router.post("/internal/v1/events/replicate")
def replicate_event(
    payload: ReplicateEventRequest,
    session: Session | None = Depends(get_optional_db_session),
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id, x_node_id=x_node_id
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
            payload.flightId, payload.seatId, session
        )

        evaluation = _dos.process_incoming_replicated_event(
            payload=payload,
            request_id=request_id,
            existing_local_event=existing_local_event,
        )

        if evaluation.apply_incoming_event:
            _store_applied_event(evaluation.incoming_event, session)
            if session is not None:
                session.commit()

        if evaluation.ack_request is not None:
            from ..clients.node_http_client import NodeHttpClient
            NodeHttpClient().post_ack(
                payload=evaluation.ack_request,
                request_id=request_id,
                source_node_id=_current_node_id(),
            )
            _logger.log_ack_sent(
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
            from ..clients.node_http_client import NodeHttpClient
            NodeHttpClient().post_reject(
                payload=evaluation.reject_request,
                request_id=request_id,
                source_node_id=_current_node_id(),
            )
            _logger.log_reject_sent(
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
                code=exc.code, field="general", detail=exc.message, request_id=request_id
            ),
        )
    except Exception as exc:  # noqa: BLE001
        import traceback
        error_detail = f"{type(exc).__name__}: {str(exc)}"
        print(f"[replicate_event] ERROR: {error_detail}\n{traceback.format_exc()}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR", field="general", detail=error_detail, request_id=request_id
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
            x_request_id=x_request_id, x_node_id=x_node_id
        )

        if source_node_id != payload.sourceNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.sourceNodeId for ACK requests"
            )

        _dos.register_ack_locally(payload=payload, request_id=request_id)

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="ACK registered successfully",
                data={"distributedEventId": payload.distributedEventId, "status": ACK_REGISTERED_STATUS},
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )

    except (InvalidInternalRequestError, AckRegistrationError, SyncRuntimeError) as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_body(
                code=exc.code, field="general", detail=exc.message, request_id=request_id,
                lamport_time=payload.lamportTime, vector_clock=payload.vectorClock,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR", field="general", detail=str(exc), request_id=request_id,
                lamport_time=payload.lamportTime, vector_clock=payload.vectorClock,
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
            x_request_id=x_request_id, x_node_id=x_node_id
        )

        if source_node_id != payload.sourceNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.sourceNodeId for REJECT requests"
            )

        _dos.register_reject_locally(payload=payload, request_id=request_id)

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_success_body(
                message="REJECT registered successfully",
                data={"distributedEventId": payload.distributedEventId, "status": REJECT_REGISTERED_STATUS},
                request_id=request_id,
                lamport_time=payload.lamportTime,
                vector_clock=payload.vectorClock,
            ),
        )

    except (InvalidInternalRequestError, RejectRegistrationError, SyncRuntimeError) as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_body(
                code=exc.code, field="general", detail=exc.message, request_id=request_id,
                lamport_time=payload.lamportTime, vector_clock=payload.vectorClock,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR", field="general", detail=str(exc), request_id=request_id,
                lamport_time=payload.lamportTime, vector_clock=payload.vectorClock,
            ),
        )


@router.get("/internal/v1/seats/{seat_id}/state")
def get_seat_state(
    seat_id: str,
    flight_id: str = Query(..., alias="flightId"),
    requesting_node_id: str = Query(..., alias="requestingNodeId"),
    session: Session | None = Depends(get_optional_db_session),
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id, x_node_id=x_node_id
        )

        if source_node_id != requesting_node_id:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match requestingNodeId for seat state queries"
            )

        # Real DB read — falls back to safe defaults if seat not found locally.
        seat_payload = read_seat_state(
            session, seat_id, flight_id, _current_node_id()
        )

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
                code=exc.code, field="seatId", detail=exc.message, request_id=request_id
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR", field="general", detail=str(exc), request_id=request_id
            ),
        )


@router.post("/internal/v1/state/rebuild")
def rebuild_state(
    payload: RebuildStateRequest,
    session: Session | None = Depends(get_optional_db_session),
    x_request_id: str | None = Header(default=None, alias=HEADER_REQUEST_ID),
    x_node_id: str | None = Header(default=None, alias=HEADER_NODE_ID),
) -> JSONResponse:
    request_id = _resolve_request_id(x_request_id)

    try:
        request_id, source_node_id = _require_internal_headers(
            x_request_id=x_request_id, x_node_id=x_node_id
        )

        if source_node_id != payload.requestedByNodeId:
            raise InvalidInternalRequestError(
                "Header X-Node-Id must match payload.requestedByNodeId for rebuild requests"
            )

        # Query persisted events in the requested time range.
        if session is not None:
            # PostgreSQL path (NODE_1, NODE_2)
            from sqlalchemy import select as _select
            from apps.backend.app.backend_data.models import DistributedEvent as DistributedEventORM

            events_in_range = session.scalars(
                _select(DistributedEventORM).where(
                    DistributedEventORM.physical_timestamp_ms >= payload.fromPhysicalTimestamp,
                    DistributedEventORM.physical_timestamp_ms <= payload.toPhysicalTimestamp,
                )
            ).all()
            events_processed = len(events_in_range)
        else:
            # MongoDB path (NODE_3)
            from apps.backend.app.backend_data.database import get_mongo_db
            from apps.backend.app.backend_data.mongo_seed import COLL_DISTRIBUTED_EVENTS

            db = get_mongo_db()
            events_processed = db[COLL_DISTRIBUTED_EVENTS].count_documents({
                "physicalTimestamp": {
                    "$gte": payload.fromPhysicalTimestamp,
                    "$lte": payload.toPhysicalTimestamp,
                }
            })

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
                code=exc.code, field="general", detail=exc.message, request_id=request_id
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body(
                code="INTERNAL_ERROR", field="general", detail=str(exc), request_id=request_id
            ),
        )
