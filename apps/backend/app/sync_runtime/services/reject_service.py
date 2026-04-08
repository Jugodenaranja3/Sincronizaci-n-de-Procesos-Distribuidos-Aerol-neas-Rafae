"""
Purpose:
Register and manage REJECT decisions received during distributed runtime
validation. This service stores REJECT records in memory as a temporary runtime
registry until persistent storage and full distributed orchestration are connected.
Owner:
Persona 4 - sync_runtime
Inputs:
RejectRequest payloads, request ids and local node context.
Outputs:
RejectResponse objects, REJECT counters and REJECT registry queries per event.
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
POST /internal/v1/events/reject
Related entities:
DistributedEvent
SyncReplicaLog
Notes:
This service only records rejections. It does not decide business validity.
Common errors:
Registering duplicated REJECTs from the same source node or accepting invalid node routing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..constants import DECISION_REJECT, REJECT_REGISTERED_STATUS
from ..internal_errors import InvalidInternalRequestError, RejectRegistrationError
from ..internal_models import RejectRequest, RejectResponse
from ..logging_runtime.distributed_logger import DistributedRuntimeLogger


@dataclass(slots=True)
class RejectRecord:
    """
    In-memory representation of one REJECT received for a distributed event.
    """

    distributed_event_id: str
    source_node_id: str
    target_node_id: str
    decision: str
    reason_code: str
    reason_detail: str
    lamport_time: int
    vector_clock: list[int]
    physical_timestamp: int
    request_id: str


class RejectService:
    """
    Runtime REJECT registry and helper operations.
    """

    def __init__(self, logger: DistributedRuntimeLogger | None = None) -> None:
        self.logger = logger or DistributedRuntimeLogger()
        self._rejects_by_event_id: dict[str, dict[str, RejectRecord]] = {}

    def register_reject(
        self,
        *,
        payload: RejectRequest,
        request_id: str,
        local_node_id: str,
    ) -> RejectResponse:
        """
        Register a REJECT received for a distributed event.
        """
        if payload.decision != DECISION_REJECT:
            raise RejectRegistrationError("REJECT payload decision must be REJECT")

        if payload.targetNodeId != local_node_id:
            raise InvalidInternalRequestError(
                "REJECT targetNodeId does not match the local node receiving the request"
            )

        event_bucket = self._rejects_by_event_id.setdefault(payload.distributedEventId, {})

        if payload.sourceNodeId in event_bucket:
            raise RejectRegistrationError(
                f"Duplicate REJECT received from source node {payload.sourceNodeId} "
                f"for event {payload.distributedEventId}"
            )

        reject_record = RejectRecord(
            distributed_event_id=payload.distributedEventId,
            source_node_id=payload.sourceNodeId,
            target_node_id=payload.targetNodeId,
            decision=payload.decision,
            reason_code=payload.reasonCode,
            reason_detail=payload.reasonDetail,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            physical_timestamp=payload.physicalTimestamp,
            request_id=request_id,
        )
        event_bucket[payload.sourceNodeId] = reject_record

        self.logger.log_reject_received(
            request_id=request_id,
            event_id=payload.distributedEventId,
            origin_node_id=payload.sourceNodeId,
            target_node_id=payload.targetNodeId,
            lamport_time=payload.lamportTime,
            vector_clock=payload.vectorClock,
            details={
                "status": REJECT_REGISTERED_STATUS,
                "reasonCode": payload.reasonCode,
                "reasonDetail": payload.reasonDetail,
                "registeredSourceCount": len(event_bucket),
            },
        )

        return RejectResponse(
            distributedEventId=payload.distributedEventId,
            status=REJECT_REGISTERED_STATUS,
        )

    def has_reject_from_source(self, distributed_event_id: str, source_node_id: str) -> bool:
        """
        Return True if the specified event already has a REJECT from the given source.
        """
        return source_node_id in self._rejects_by_event_id.get(distributed_event_id, {})

    def get_reject_count(self, distributed_event_id: str) -> int:
        """
        Return the number of REJECTs registered for one distributed event.
        """
        return len(self._rejects_by_event_id.get(distributed_event_id, {}))

    def get_registered_sources(self, distributed_event_id: str) -> list[str]:
        """
        Return the list of node ids that already rejected the event.
        """
        return list(self._rejects_by_event_id.get(distributed_event_id, {}).keys())

    def get_reject_records(self, distributed_event_id: str) -> list[RejectRecord]:
        """
        Return all REJECT records stored for the event.
        """
        return list(self._rejects_by_event_id.get(distributed_event_id, {}).values())

    def clear_event(self, distributed_event_id: str) -> None:
        """
        Remove all REJECT records associated with one distributed event.
        """
        self._rejects_by_event_id.pop(distributed_event_id, None)

    def snapshot(self) -> dict[str, Any]:
        """
        Return a serializable view of the current REJECT registry.
        """
        return {
            event_id: [
                {
                    "sourceNodeId": record.source_node_id,
                    "reasonCode": record.reason_code,
                }
                for record in event_records.values()
            ]
            for event_id, event_records in self._rejects_by_event_id.items()
        }