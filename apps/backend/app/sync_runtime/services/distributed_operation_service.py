"""
Purpose:
Orchestrate the runtime-side distributed operation flow by consuming sync_logic
(Lamport, VectorClock, DistributedEvent, ordering and conflict resolution) and
connecting it with replication, ACK/REJECT handling, timeout validation and logs.

Owner:
Persona 4 - sync_runtime

Inputs:
- operation metadata for local distributed events
- incoming replicated events from other nodes
- shared AckService and RejectService instances
- operation start timestamps for timeout control

Outputs:
- local DistributedEvent objects
- replication payloads
- ACK / REJECT requests
- runtime decisions for confirm, reject, revert or pending states

Dependencies:
- dataclasses
- time
- typing
- apps.backend.app.sync_logic.lamport_clock
- apps.backend.app.sync_logic.vector_clock
- apps.backend.app.sync_logic.distributed_event
- apps.backend.app.sync_logic.conflict_resolution
- sync_runtime.constants
- sync_runtime.internal_errors
- sync_runtime.internal_models
- sync_runtime.logging_runtime.distributed_logger
- sync_runtime.services.replication_service
- sync_runtime.services.ack_service
- sync_runtime.services.reject_service
- sync_runtime.timeout.timeout_policy

Config keys used:
- DISTRIBUTED_TIMEOUT_SECONDS

Related endpoints:
- POST /internal/v1/events/replicate
- POST /internal/v1/events/ack
- POST /internal/v1/events/reject

Related entities:
- DistributedEvent
- SyncReplicaLog
- Seat

Common errors:
- creating events with invalid node ids
- treating replication as final confirmation before ACK/REJECT phase
- not sharing AckService / RejectService registries with internal routes
- trying to resolve conflicts without real sync_logic imports
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from apps.backend.app.sync_logic.conflict_resolution import (
    events_are_incompatible_for_same_seat,
    resolve_seat_conflict,
)
from apps.backend.app.sync_logic.distributed_event import DistributedEvent
from apps.backend.app.sync_logic.lamport_clock import LamportClock
from apps.backend.app.sync_logic.vector_clock import VectorClock

from ..constants import (
    DECISION_ACK,
    DECISION_REJECT,
    ENTITY_TYPE_SEAT,
    REPLICATION_STATUS_RECEIVED,
    VALID_NODE_IDS,
)
from ..internal_errors import (
    DistributedOperationAbortError,
    DistributedTimeoutError,
    InvalidInternalRequestError,
    ReplicationError,
)
from ..internal_models import AckRequest, RejectRequest, ReplicateEventRequest
from ..logging_runtime.distributed_logger import DistributedRuntimeLogger
from ..services.ack_service import AckService
from ..services.reject_service import RejectService
from ..services.replication_service import ReplicationBatchResult, ReplicationService
from ..timeout.timeout_policy import (
    get_remaining_timeout_ms,
    is_timeout_exceeded,
    now_epoch_ms,
    require_not_timed_out,
)


@dataclass(slots=True)
class DistributedOperationResult:
    """
    High-level runtime outcome for one distributed operation.
    """

    request_id: str
    distributed_event_id: str
    origin_node_id: str
    operation_name: str
    event: DistributedEvent
    replication_received_count: int
    replication_failure_count: int
    ack_count: int
    reject_count: int
    confirmed: bool
    reverted: bool
    timed_out: bool
    pending: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RemoteEventEvaluationResult:
    """
    Runtime decision when a node evaluates one incoming replicated event.
    """

    request_id: str
    local_node_id: str
    incoming_event: DistributedEvent
    decision: str
    apply_incoming_event: bool
    ack_request: AckRequest | None = None
    reject_request: RejectRequest | None = None
    conflict_reason_code: str = ""
    conflict_reason_detail: str = ""
    details: dict[str, Any] = field(default_factory=dict)


class DistributedOperationService:
    """
    Runtime orchestration service that bridges sync_logic and sync_runtime.

    Important:
    The AckService and RejectService instances passed here must be the same
    instances used by the internal ACK/REJECT routes if you want finalize_*()
    to see the real runtime registry state.
    """

    def __init__(
        self,
        *,
        node_id: str,
        replication_service: ReplicationService | None = None,
        ack_service: AckService | None = None,
        reject_service: RejectService | None = None,
        logger: DistributedRuntimeLogger | None = None,
        lamport_clock: LamportClock | None = None,
        vector_clock: VectorClock | None = None,
    ) -> None:
        if node_id not in VALID_NODE_IDS:
            raise InvalidInternalRequestError(
                f"Invalid node_id for DistributedOperationService: {node_id}"
            )

        self.node_id = node_id
        self.logger = logger or DistributedRuntimeLogger()
        self.replication_service = replication_service or ReplicationService(logger=self.logger)
        self.ack_service = ack_service or AckService(logger=self.logger)
        self.reject_service = reject_service or RejectService(logger=self.logger)

        self.lamport_clock = lamport_clock or LamportClock(node_id=node_id)
        self.vector_clock = vector_clock or VectorClock(node_id=node_id)

    # ------------------------------------------------------------------
    # LOCAL EVENT CREATION
    # ------------------------------------------------------------------

    def create_local_event(
        self,
        *,
        event_type: str,
        entity_type: str,
        entity_id: str,
        flight_id: str,
        seat_id: str,
        operation_name: str,
        payload_json: dict[str, Any],
        reservation_id: str = "",
        ticket_id: str = "",
        passenger_id: str = "",
        physical_timestamp: int | None = None,
    ) -> DistributedEvent:
        """
        Create a local DistributedEvent using real Lamport and VectorClock ticks.
        """
        lamport_time = self.lamport_clock.tick()
        vector_clock = self.vector_clock.tick()
        event_id = self._generate_event_id(
            event_type=event_type,
            lamport_time=lamport_time,
            physical_timestamp=physical_timestamp,
        )

        payload = dict(payload_json)
        payload.setdefault("operation", operation_name)

        event = DistributedEvent(
            id=event_id,
            eventType=event_type,
            entityType=entity_type,
            entityId=entity_id,
            flightId=flight_id,
            seatId=seat_id,
            reservationId=reservation_id or "",
            ticketId=ticket_id or "",
            passengerId=passenger_id or "",
            originNodeId=self.node_id,
            targetNodeId="",
            lamportTime=lamport_time,
            vectorClock=vector_clock,
            physicalTimestamp=physical_timestamp or now_epoch_ms(),
            payloadJson=payload,
            eventStatus="CREATED",
            conflictFlag=False,
            conflictResolutionNote="",
        )
        return event

    def build_replication_payloads(
        self,
        *,
        event: DistributedEvent,
    ) -> list[ReplicateEventRequest]:
        """
        Build one ReplicateEventRequest per peer node from a local DistributedEvent.
        """
        peer_node_ids = self.replication_service.get_peer_node_ids(event.originNodeId)
        payloads: list[ReplicateEventRequest] = []

        for target_node_id in peer_node_ids:
            payloads.append(
                ReplicateEventRequest(
                    distributedEventId=event.id,
                    eventType=event.eventType,
                    entityType=event.entityType,
                    entityId=event.entityId,
                    flightId=event.flightId,
                    seatId=event.seatId,
                    reservationId=event.reservationId or "",
                    ticketId=event.ticketId or "",
                    passengerId=event.passengerId or "",
                    originNodeId=event.originNodeId,
                    targetNodeId=target_node_id,
                    lamportTime=event.lamportTime,
                    vectorClock=list(event.vectorClock),
                    physicalTimestamp=event.physicalTimestamp,
                    payloadJson={
                        "operation": event.payloadJson.get("operation", ""),
                        "seatStateBefore": event.payloadJson.get("seatStateBefore", ""),
                        "seatStateAfter": event.payloadJson.get("seatStateAfter", ""),
                    },
                )
            )

        return payloads

    # ------------------------------------------------------------------
    # OPERATION START / REPLICATION PHASE
    # ------------------------------------------------------------------

    def start_distributed_operation(
        self,
        *,
        request_id: str,
        operation_name: str,
        event_type: str,
        flight_id: str,
        seat_id: str,
        seat_state_before: str,
        seat_state_after: str,
        passenger_id: str = "",
        reservation_id: str = "",
        ticket_id: str = "",
        entity_type: str = ENTITY_TYPE_SEAT,
        entity_id: str | None = None,
        operation_started_at_ms: int | None = None,
        extra_payload: dict[str, Any] | None = None,
    ) -> DistributedOperationResult:
        """
        Create a local event and replicate it to peer nodes.

        This method does NOT treat replication as final success. It only completes
        the creation + replication phase. Final confirmation must be checked later
        through finalize_distributed_operation() after ACK / REJECT arrive.
        """
        started_at = operation_started_at_ms or now_epoch_ms()

        require_not_timed_out(
            start_physical_timestamp_ms=started_at,
            context_message="Distributed operation timed out before local event creation",
        )

        payload_json = {
            "operation": operation_name,
            "seatStateBefore": seat_state_before,
            "seatStateAfter": seat_state_after,
        }
        if extra_payload:
            payload_json.update(extra_payload)

        event = self.create_local_event(
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id or seat_id,
            flight_id=flight_id,
            seat_id=seat_id,
            operation_name=operation_name,
            payload_json=payload_json,
            reservation_id=reservation_id,
            ticket_id=ticket_id,
            passenger_id=passenger_id,
        )

        payloads = self.build_replication_payloads(event=event)
        batch_result = self.replication_service.replicate_to_other_nodes(
            payloads=payloads,
            request_id=request_id,
            source_node_id=self.node_id,
            operation_started_at_ms=started_at,
        )

        # Replication phase is complete here; confirmation still depends on ACK / REJECT.
        message = (
            "Local distributed event created and replicated to peer nodes"
            if batch_result.failed_count == 0
            else "Local distributed event created but replication has failures"
        )

        return DistributedOperationResult(
            request_id=request_id,
            distributed_event_id=event.id,
            origin_node_id=self.node_id,
            operation_name=operation_name,
            event=event,
            replication_received_count=batch_result.received_count,
            replication_failure_count=batch_result.failed_count,
            ack_count=self.ack_service.get_ack_count(event.id),
            reject_count=self.reject_service.get_reject_count(event.id),
            confirmed=False,
            reverted=batch_result.failed_count > 0,
            timed_out=False,
            pending=batch_result.failed_count == 0,
            message=message,
            details={
                "remainingTimeoutMs": get_remaining_timeout_ms(started_at),
                "replicationFailures": [
                    {
                        "targetNodeId": failure.target_node_id,
                        "errorCode": failure.error_code,
                        "errorMessage": failure.error_message,
                    }
                    for failure in batch_result.failures
                ],
            },
        )

    def finalize_distributed_operation(
        self,
        *,
        request_id: str,
        event: DistributedEvent,
        operation_name: str,
        operation_started_at_ms: int,
        wait_for_peer_acks: bool = False,
    ) -> DistributedOperationResult:
        """
        Finalize an already-started distributed operation based on ACK / REJECT and timeout.

        If wait_for_peer_acks is enabled, this method will poll the shared ACK
        registry until the expected peer acknowledgements arrive or the timeout
        is exceeded.
        """
        ack_count = self.ack_service.get_ack_count(event.id)
        reject_count = self.reject_service.get_reject_count(event.id)

        if wait_for_peer_acks:
            remaining_ms = get_remaining_timeout_ms(operation_started_at_ms)
            poll_interval_s = 0.05
            while (
                ack_count < self.expected_peer_ack_count()
                and reject_count == 0
                and remaining_ms > 0
            ):
                time.sleep(min(poll_interval_s, remaining_ms / 1000))
                ack_count = self.ack_service.get_ack_count(event.id)
                reject_count = self.reject_service.get_reject_count(event.id)
                remaining_ms = get_remaining_timeout_ms(operation_started_at_ms)

        timed_out = is_timeout_exceeded(
            start_physical_timestamp_ms=operation_started_at_ms,
        )

        if reject_count > 0:
            self.logger.log_operation_reverted(
                request_id=request_id,
                event_id=event.id,
                origin_node_id=self.node_id,
                target_node_id="",
                lamport_time=event.lamportTime,
                vector_clock=list(event.vectorClock),
                details={
                    "phase": "finalize_distributed_operation",
                    "reason": "One or more peer nodes rejected the event",
                    "ackCount": ack_count,
                    "rejectCount": reject_count,
                },
            )
            return DistributedOperationResult(
                request_id=request_id,
                distributed_event_id=event.id,
                origin_node_id=self.node_id,
                operation_name=operation_name,
                event=event,
                replication_received_count=2,
                replication_failure_count=0,
                ack_count=ack_count,
                reject_count=reject_count,
                confirmed=False,
                reverted=True,
                timed_out=False,
                pending=False,
                message="Distributed operation rejected by at least one peer node",
                details={},
            )

        if timed_out:
            self.logger.log_timeout(
                request_id=request_id,
                event_id=event.id,
                origin_node_id=self.node_id,
                target_node_id="",
                lamport_time=event.lamportTime,
                vector_clock=list(event.vectorClock),
                details={
                    "phase": "finalize_distributed_operation",
                    "ackCount": ack_count,
                    "rejectCount": reject_count,
                },
            )
            return DistributedOperationResult(
                request_id=request_id,
                distributed_event_id=event.id,
                origin_node_id=self.node_id,
                operation_name=operation_name,
                event=event,
                replication_received_count=2,
                replication_failure_count=0,
                ack_count=ack_count,
                reject_count=reject_count,
                confirmed=False,
                reverted=True,
                timed_out=True,
                pending=False,
                message="Distributed operation timed out before full validation",
                details={},
            )

        if ack_count >= self.expected_peer_ack_count():
            self.logger.log_operation_confirmed(
                request_id=request_id,
                event_id=event.id,
                origin_node_id=self.node_id,
                target_node_id="",
                lamport_time=event.lamportTime,
                vector_clock=list(event.vectorClock),
                details={
                    "phase": "finalize_distributed_operation",
                    "ackCount": ack_count,
                    "rejectCount": reject_count,
                },
            )
            return DistributedOperationResult(
                request_id=request_id,
                distributed_event_id=event.id,
                origin_node_id=self.node_id,
                operation_name=operation_name,
                event=event,
                replication_received_count=2,
                replication_failure_count=0,
                ack_count=ack_count,
                reject_count=reject_count,
                confirmed=True,
                reverted=False,
                timed_out=False,
                pending=False,
                message="Distributed operation fully validated and confirmed",
                details={},
            )

        return DistributedOperationResult(
            request_id=request_id,
            distributed_event_id=event.id,
            origin_node_id=self.node_id,
            operation_name=operation_name,
            event=event,
            replication_received_count=2,
            replication_failure_count=0,
            ack_count=ack_count,
            reject_count=reject_count,
            confirmed=False,
            reverted=False,
            timed_out=False,
            pending=True,
            message="Distributed operation is still waiting for peer ACKs",
            details={
                "expectedAckCount": self.expected_peer_ack_count(),
                "currentAckCount": ack_count,
            },
        )

    # ------------------------------------------------------------------
    # REMOTE EVENT EVALUATION / ACK-REJECT PREPARATION
    # ------------------------------------------------------------------

    def process_incoming_replicated_event(
        self,
        *,
        payload: ReplicateEventRequest,
        request_id: str,
        existing_local_event: DistributedEvent | None = None,
    ) -> RemoteEventEvaluationResult:
        """
        Evaluate one incoming replicated event against the local logical state.

        This method:
        - updates local Lamport and VectorClock from the remote event
        - converts the runtime payload into a real sync_logic DistributedEvent
        - resolves conflict if a conflicting local event already exists
        - prepares either ACK or REJECT for the origin node

        It does not persist anything by itself.
        """
        # Receiving a remote event updates local clocks according to sync_logic.
        self.lamport_clock.update_from_remote(payload.lamportTime)
        self.vector_clock.update_from_remote(payload.vectorClock)

        incoming_event = self._replicate_payload_to_distributed_event(payload)

        if existing_local_event and events_are_incompatible_for_same_seat(
            existing_local_event,
            incoming_event,
        ):
            conflict_result = resolve_seat_conflict(existing_local_event, incoming_event)

            if conflict_result.winner.id == incoming_event.id:
                ack_request = self.build_ack_request(
                    distributed_event_id=incoming_event.id,
                    target_node_id=incoming_event.originNodeId,
                )
                return RemoteEventEvaluationResult(
                    request_id=request_id,
                    local_node_id=self.node_id,
                    incoming_event=incoming_event,
                    decision=DECISION_ACK,
                    apply_incoming_event=True,
                    ack_request=ack_request,
                    reject_request=None,
                    conflict_reason_code="",
                    conflict_reason_detail="",
                    details={
                        "relation": conflict_result.relation,
                        "winnerId": conflict_result.winner.id,
                        "loserId": conflict_result.loser.id,
                        "winnerStatus": conflict_result.winnerStatus,
                        "loserStatus": conflict_result.loserStatus,
                    },
                )

            reject_request = self.build_reject_request(
                distributed_event_id=incoming_event.id,
                target_node_id=incoming_event.originNodeId,
                reason_code=conflict_result.reasonCode,
                reason_detail=conflict_result.reasonDetail,
            )
            return RemoteEventEvaluationResult(
                request_id=request_id,
                local_node_id=self.node_id,
                incoming_event=incoming_event,
                decision=DECISION_REJECT,
                apply_incoming_event=False,
                ack_request=None,
                reject_request=reject_request,
                conflict_reason_code=conflict_result.reasonCode,
                conflict_reason_detail=conflict_result.reasonDetail,
                details={
                    "relation": conflict_result.relation,
                    "winnerId": conflict_result.winner.id,
                    "loserId": conflict_result.loser.id,
                    "winnerStatus": conflict_result.winnerStatus,
                    "loserStatus": conflict_result.loserStatus,
                },
            )

        ack_request = self.build_ack_request(
            distributed_event_id=incoming_event.id,
            target_node_id=incoming_event.originNodeId,
        )
        return RemoteEventEvaluationResult(
            request_id=request_id,
            local_node_id=self.node_id,
            incoming_event=incoming_event,
            decision=DECISION_ACK,
            apply_incoming_event=True,
            ack_request=ack_request,
            reject_request=None,
            details={
                "reason": "No incompatible local event detected for the incoming replicated event"
            },
        )

    def build_ack_request(
        self,
        *,
        distributed_event_id: str,
        target_node_id: str,
    ) -> AckRequest:
        """
        Build an ACK message using real local logical clocks.
        """
        lamport_time = self.lamport_clock.tick()
        vector_clock = self.vector_clock.tick()

        return AckRequest(
            distributedEventId=distributed_event_id,
            sourceNodeId=self.node_id,
            targetNodeId=target_node_id,
            decision=DECISION_ACK,
            lamportTime=lamport_time,
            vectorClock=vector_clock,
            physicalTimestamp=now_epoch_ms(),
        )

    def build_reject_request(
        self,
        *,
        distributed_event_id: str,
        target_node_id: str,
        reason_code: str,
        reason_detail: str,
    ) -> RejectRequest:
        """
        Build a REJECT message using real local logical clocks.
        """
        lamport_time = self.lamport_clock.tick()
        vector_clock = self.vector_clock.tick()

        return RejectRequest(
            distributedEventId=distributed_event_id,
            sourceNodeId=self.node_id,
            targetNodeId=target_node_id,
            decision=DECISION_REJECT,
            reasonCode=reason_code,
            reasonDetail=reason_detail,
            lamportTime=lamport_time,
            vectorClock=vector_clock,
            physicalTimestamp=now_epoch_ms(),
        )

    def register_ack_locally(self, *, payload: AckRequest, request_id: str) -> None:
        """
        Register one ACK using the shared runtime ACK service.
        """
        self.ack_service.register_ack(
            payload=payload,
            request_id=request_id,
            local_node_id=self.node_id,
        )

    def register_reject_locally(self, *, payload: RejectRequest, request_id: str) -> None:
        """
        Register one REJECT using the shared runtime REJECT service.
        """
        self.reject_service.register_reject(
            payload=payload,
            request_id=request_id,
            local_node_id=self.node_id,
        )

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------

    def expected_peer_ack_count(self) -> int:
        """
        Return how many peer acknowledgements are required in a 3-node topology.
        """
        return 2

    def clear_operation_state(self, distributed_event_id: str) -> None:
        """
        Clear ACK / REJECT runtime registries for one distributed event.
        """
        self.ack_service.clear_event(distributed_event_id)
        self.reject_service.clear_event(distributed_event_id)

    def _replicate_payload_to_distributed_event(
        self,
        payload: ReplicateEventRequest,
    ) -> DistributedEvent:
        """
        Convert one runtime replication payload into a real sync_logic DistributedEvent.
        """
        return DistributedEvent(
            id=payload.distributedEventId,
            eventType=payload.eventType,
            entityType=payload.entityType,
            entityId=payload.entityId,
            flightId=payload.flightId,
            seatId=payload.seatId,
            reservationId=payload.reservationId or "",
            ticketId=payload.ticketId or "",
            passengerId=payload.passengerId or "",
            originNodeId=payload.originNodeId,
            targetNodeId=payload.targetNodeId,
            lamportTime=payload.lamportTime,
            vectorClock=list(payload.vectorClock),
            physicalTimestamp=payload.physicalTimestamp,
            payloadJson=dict(payload.payloadJson.model_dump()),
            eventStatus="REPLICATED",
            conflictFlag=False,
            conflictResolutionNote="",
        )

    def _generate_event_id(
        self,
        *,
        event_type: str,
        lamport_time: int,
        physical_timestamp: int | None = None,
    ) -> str:
        """
        Generate a stable internal event id without depending on backend persistence.
        """
        ts = physical_timestamp or now_epoch_ms()
        safe_event_type = event_type.replace("_", "-")
        return f"EVENT-{safe_event_type}-{self.node_id}-{lamport_time}-{ts}"