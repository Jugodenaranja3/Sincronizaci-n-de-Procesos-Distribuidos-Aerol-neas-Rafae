"""
Purpose:
Register and manage ACK decisions received during distributed runtime validation.
This service stores ACK records in memory as a temporary runtime registry until
persistent storage and full distributed orchestration are connected.
Owner:
Persona 4 - sync_runtime
Inputs:
AckRequest payloads, request ids and local node context.
Outputs:
AckResponse objects, ACK counters and ACK registry queries per distributed event.
Dependencies:
dataclasses
typing
sync_runtime.constants
sync_runtime.internal_errors
sync_runtime.internal_models
sync_runtime.logging_runtime.distributed_logger
Config keys used:
None directly.
Related endpoints:
POST /internal/v1/events/ack
Related entities:
DistributedEvent
SyncReplicaLog
Notes:
This is a runtime service. It does not decide conflict winners.
Common errors:
Registering duplicated ACKs from the same source node or accepting invalid node routing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..constants import ACK_REGISTERED_STATUS, DECISION_ACK
from ..internal_errors import AckRegistrationError, InvalidInternalRequestError
from ..internal_models import AckRequest, AckResponse
from ..logging_runtime.distributed_logger import DistributedRuntimeLogger


@dataclass(slots=True)
class AckRecord:
    """
    In-memory representation of one ACK received for a distributed event.
    """

    distributed_event_id: str
    source_node_id: str
    target_node_id: str
    decision: str
    lamport_time: int
    vector_clock: list[int]
    physical_timestamp: int
    request_id: str


class AckService:
    """
    Runtime ACK registry and helper operations.
    """

    def __init__(self, logger: DistributedRuntimeLogger | None = None) -> None:
        self.logger = logger or DistributedRuntimeLogger()
        self._acks_by_event_id: dict[str, dict[str, AckRecord]] = {}

    def register_ack(
        self,
        *,
        payload: AckRequest,
        request_id: str,
        local_node_id: str,
    ) -> AckResponse:
        """
        Register an ACK received for a distributed event.
        """
        if payload.decision != DECISION_ACK:
            raise AckRegistrationError("ACK payload decision must be ACK")

        if payload.targetNodeId != local_node_id:
            raise InvalidInternalRequestError(
                "ACK targetNodeId does not match the local node receiving the request"
            )

        event_bucket = self._acks_by_event_id.setdefault(payload.distributedEventId, {})

        if payload.sourceNodeId in event_bucket:
            raise AckRegistrationError(
                f"Duplicate ACK received from source node {payload.sourceNodeId} "
                f"for event {payload.distributedEventId}"
            )

        ack_record = AckRecord(
            distributed_event_id=payload.distributedEventId,
            source_node_id=payload.sourceNodeId,
            target_node_id=payload.targetNodeId,
            decision=payload.decision,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            physical_timestamp=payload.physicalTimestamp,
            request_id=request_id,
        )
        event_bucket[payload.sourceNodeId] = ack_record

        self.logger.log_ack_received(
            request_id=request_id,
            event_id=payload.distributedEventId,
            origin_node_id=payload.sourceNodeId,
            target_node_id=payload.targetNodeId,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            details={
                "status": ACK_REGISTERED_STATUS,
                "registeredSourceCount": len(event_bucket),
            },
        )

        return AckResponse(
            distributedEventId=payload.distributedEventId,
            status=ACK_REGISTERED_STATUS,
        )

    def has_ack_from_source(self, distributed_event_id: str, source_node_id: str) -> bool:
        """
        Return True if the specified event already has an ACK from the given source.
        """
        return source_node_id in self._acks_by_event_id.get(distributed_event_id, {})

    def get_ack_count(self, distributed_event_id: str) -> int:
        """
        Return the number of ACKs registered for one distributed event.
        """
        return len(self._acks_by_event_id.get(distributed_event_id, {}))

    def get_registered_sources(self, distributed_event_id: str) -> list[str]:
        """
        Return the list of node ids that already ACKed the event.
        """
        return list(self._acks_by_event_id.get(distributed_event_id, {}).keys())

    def get_ack_records(self, distributed_event_id: str) -> list[AckRecord]:
        """
        Return all ACK records stored for the event.
        """
        return list(self._acks_by_event_id.get(distributed_event_id, {}).values())

    def clear_event(self, distributed_event_id: str) -> None:
        """
        Remove all ACK records associated with one distributed event.
        """
        self._acks_by_event_id.pop(distributed_event_id, None)

    def snapshot(self) -> dict[str, Any]:
        """
        Return a serializable view of the current ACK registry.
        """
        return {
            event_id: [record.source_node_id for record in event_records.values()]
            for event_id, event_records in self._acks_by_event_id.items()
        }