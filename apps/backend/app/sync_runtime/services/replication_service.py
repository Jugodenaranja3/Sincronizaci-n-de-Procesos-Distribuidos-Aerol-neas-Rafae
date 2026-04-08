"""
Purpose:
Coordinate replication of distributed events from one node to the other nodes
through the official internal runtime client, while enforcing timeout checks and
structured runtime logging.
Owner:
Persona 4 - sync_runtime
Inputs:
Replicate event payloads, request ids, source node ids and operation start times.
Outputs:
Replication responses, batch replication results and runtime exceptions on failure.
Dependencies:
dataclasses
typing
sync_runtime.clients.node_http_client
sync_runtime.constants
sync_runtime.internal_errors
sync_runtime.internal_models
sync_runtime.logging_runtime.distributed_logger
sync_runtime.timeout.timeout_policy
Config keys used:
DISTRIBUTED_TIMEOUT_SECONDS
Related endpoints:
POST /internal/v1/events/replicate
Related entities:
DistributedEvent
SyncReplicaLog
Seat
Common errors:
Replicating to the origin node, skipping timeout validation, swallowing remote
errors, or treating partial replication as full success.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..clients.node_http_client import NodeHttpClient
from ..constants import (
    NODE_1,
    NODE_2,
    NODE_3,
    REPLICATION_STATUS_RECEIVED,
    VALID_NODE_IDS,
)
from ..internal_errors import (
    DistributedTimeoutError,
    InvalidInternalRequestError,
    ReplicationError,
)
from ..internal_models import ReplicateEventRequest, ReplicateEventResponse
from ..logging_runtime.distributed_logger import DistributedRuntimeLogger
from ..timeout.timeout_policy import get_remaining_timeout_ms, require_not_timed_out


@dataclass(slots=True)
class ReplicationFailure:
    """
    Represents a failed replication attempt to a specific target node.
    """

    target_node_id: str
    error_code: str
    error_message: str


@dataclass(slots=True)
class ReplicationBatchResult:
    """
    Aggregates successful and failed replications in one distributed operation.
    """

    origin_node_id: str
    request_id: str
    distributed_event_id: str
    successes: list[ReplicateEventResponse] = field(default_factory=list)
    failures: list[ReplicationFailure] = field(default_factory=list)

    @property
    def expected_success_count(self) -> int:
        return 2

    @property
    def is_fully_replicated(self) -> bool:
        return len(self.successes) == self.expected_success_count and not self.failures

    @property
    def received_count(self) -> int:
        return len(self.successes)

    @property
    def failed_count(self) -> int:
        return len(self.failures)


class ReplicationService:
    """
    Service responsible for sending replicated events to peer nodes.
    """

    def __init__(
        self,
        node_http_client: NodeHttpClient | None = None,
        logger: DistributedRuntimeLogger | None = None,
    ) -> None:
        self.node_http_client = node_http_client or NodeHttpClient()
        self.logger = logger or DistributedRuntimeLogger()

    def get_peer_node_ids(self, origin_node_id: str) -> list[str]:
        """
        Return the two peer nodes that must receive replicated events.
        """
        if origin_node_id not in VALID_NODE_IDS:
            raise InvalidInternalRequestError(
                f"Invalid origin node id: {origin_node_id}. Valid values: {VALID_NODE_IDS}"
            )

        all_nodes = [NODE_1, NODE_2, NODE_3]
        return [node_id for node_id in all_nodes if node_id != origin_node_id]

    def replicate_to_target(
        self,
        *,
        payload: ReplicateEventRequest,
        request_id: str,
        source_node_id: str,
        operation_started_at_ms: int,
    ) -> ReplicateEventResponse:
        """
        Replicate a distributed event to a single target node with timeout enforcement.
        """
        if payload.targetNodeId == source_node_id:
            raise InvalidInternalRequestError("A node cannot replicate an event to itself")

        require_not_timed_out(
            start_physical_timestamp_ms=operation_started_at_ms,
            context_message="Distributed replication timed out before sending event",
        )

        self.logger.log_replicate_sent(
            request_id=request_id,
            event_id=payload.distributedEventId,
            origin_node_id=source_node_id,
            target_node_id=payload.targetNodeId,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            details={
                "flightId": payload.flightId,
                "seatId": payload.seatId,
                "eventType": payload.eventType,
                "remainingTimeoutMs": get_remaining_timeout_ms(operation_started_at_ms),
            },
        )

        response = self.node_http_client.post_replicate(
            payload=payload,
            request_id=request_id,
            source_node_id=source_node_id,
        )

        self.logger.log_replicate_received(
            request_id=request_id,
            event_id=payload.distributedEventId,
            origin_node_id=source_node_id,
            target_node_id=payload.targetNodeId,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            details={
                "replicationStatus": response.replicationStatus,
                "flightId": payload.flightId,
                "seatId": payload.seatId,
            },
        )

        return response

    def replicate_to_other_nodes(
        self,
        *,
        payloads: list[ReplicateEventRequest],
        request_id: str,
        source_node_id: str,
        operation_started_at_ms: int,
    ) -> ReplicationBatchResult:
        """
        Replicate one distributed event to all peer nodes and collect all results.
        """
        if not payloads:
            raise InvalidInternalRequestError("Replication payload list cannot be empty")

        distributed_event_id = payloads[0].distributedEventId
        batch_result = ReplicationBatchResult(
            origin_node_id=source_node_id,
            request_id=request_id,
            distributed_event_id=distributed_event_id,
        )

        for payload in payloads:
            try:
                response = self.replicate_to_target(
                    payload=payload,
                    request_id=request_id,
                    source_node_id=source_node_id,
                    operation_started_at_ms=operation_started_at_ms,
                )
                if response.replicationStatus != REPLICATION_STATUS_RECEIVED:
                    raise ReplicationError(
                        f"Unexpected replication status from {payload.targetNodeId}: "
                        f"{response.replicationStatus}"
                    )
                batch_result.successes.append(response)

            except DistributedTimeoutError as exc:
                self.logger.log_timeout(
                    request_id=request_id,
                    event_id=payload.distributedEventId,
                    origin_node_id=source_node_id,
                    target_node_id=payload.targetNodeId,
                    lamport_time=payload.lamportTime,
                    vector_clock=payload.vectorClock,
                    details={
                        "reason": str(exc),
                        "phase": "replicate_to_other_nodes",
                    },
                )
                batch_result.failures.append(
                    ReplicationFailure(
                        target_node_id=payload.targetNodeId,
                        error_code="DISTRIBUTED_TIMEOUT",
                        error_message=str(exc),
                    )
                )

            except ReplicationError as exc:
                batch_result.failures.append(
                    ReplicationFailure(
                        target_node_id=payload.targetNodeId,
                        error_code="REPLICATION_FAILED",
                        error_message=str(exc),
                    )
                )

            except Exception as exc:  # noqa: BLE001
                batch_result.failures.append(
                    ReplicationFailure(
                        target_node_id=payload.targetNodeId,
                        error_code="UNEXPECTED_RUNTIME_ERROR",
                        error_message=str(exc),
                    )
                )

        return batch_result

    def require_full_replication(self, batch_result: ReplicationBatchResult) -> None:
        """
        Raise an error if the event was not successfully received by both peer nodes.
        """
        if batch_result.is_fully_replicated:
            return

        failure_summary = [
            f"{failure.target_node_id}:{failure.error_code}"
            for failure in batch_result.failures
        ]
        raise ReplicationError(
            "Full replication was not achieved. "
            f"Successes={batch_result.received_count}, "
            f"Failures={batch_result.failed_count}, "
            f"Details={failure_summary}"
        )