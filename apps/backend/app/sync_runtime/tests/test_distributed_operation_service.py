"""
Purpose:
Validate the integration between sync_runtime and sync_logic through
DistributedOperationService without depending on backend_data or backend_business.

Owner:
Persona 4 - sync_runtime

Inputs:
- local distributed operations
- incoming replicated payloads
- in-memory ACK / REJECT runtime flow

Outputs:
- unit/integration validation of event creation, payload generation,
  ACK decisions and conflict resolution

Dependencies:
- unittest
- apps.backend.app.sync_runtime.services.distributed_operation_service
- apps.backend.app.sync_runtime.internal_models
- apps.backend.app.sync_logic.distributed_event

Config keys used:
- None directly

Related endpoints:
- Consumed indirectly through distributed runtime orchestration

Related entities:
- DistributedEvent
- Seat

Common errors:
- mismatched node ids
- invalid event types
- wrong payload structure
- conflict resolution not matching sync_logic rules
"""

import threading
import time
import unittest

from apps.backend.app.sync_runtime.internal_models import AckRequest, ReplicateEventRequest
from apps.backend.app.sync_runtime.services.distributed_operation_service import (
    DistributedOperationService,
)


class TestDistributedOperationService(unittest.TestCase):
    def setUp(self) -> None:
        self.service = DistributedOperationService(node_id="NODE_1")

    def test_create_local_event_assigns_real_sync_logic_metadata(self) -> None:
        event = self.service.create_local_event(
            event_type="SEAT_RESERVED",
            entity_type="Seat",
            entity_id="SEAT-001",
            flight_id="FLIGHT-001",
            seat_id="SEAT-001",
            operation_name="RESERVE_SEAT",
            payload_json={
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
            passenger_id="PASSENGER-001",
            reservation_id="RESERVATION-001",
        )

        self.assertEqual(event.eventType, "SEAT_RESERVED")
        self.assertEqual(event.originNodeId, "NODE_1")
        self.assertEqual(event.flightId, "FLIGHT-001")
        self.assertEqual(event.seatId, "SEAT-001")
        self.assertEqual(event.passengerId, "PASSENGER-001")
        self.assertEqual(event.reservationId, "RESERVATION-001")
        self.assertEqual(event.lamportTime, 1)
        self.assertEqual(event.vectorClock, [1, 0, 0])
        self.assertEqual(event.payloadJson["operation"], "RESERVE_SEAT")
        self.assertEqual(event.payloadJson["seatStateBefore"], "AVAILABLE")
        self.assertEqual(event.payloadJson["seatStateAfter"], "RESERVED")

    def test_build_replication_payloads_creates_two_peer_requests(self) -> None:
        event = self.service.create_local_event(
            event_type="SEAT_RESERVED",
            entity_type="Seat",
            entity_id="SEAT-001",
            flight_id="FLIGHT-001",
            seat_id="SEAT-001",
            operation_name="RESERVE_SEAT",
            payload_json={
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
            passenger_id="PASSENGER-001",
            reservation_id="RESERVATION-001",
        )

        payloads = self.service.build_replication_payloads(event=event)

        self.assertEqual(len(payloads), 2)
        target_nodes = sorted(payload.targetNodeId for payload in payloads)
        self.assertEqual(target_nodes, ["NODE_2", "NODE_3"])

        for payload in payloads:
            self.assertEqual(payload.distributedEventId, event.id)
            self.assertEqual(payload.originNodeId, "NODE_1")
            self.assertEqual(payload.flightId, "FLIGHT-001")
            self.assertEqual(payload.seatId, "SEAT-001")
            self.assertEqual(payload.lamportTime, event.lamportTime)
            self.assertEqual(payload.vectorClock, event.vectorClock)
            self.assertEqual(payload.payloadJson.operation, "RESERVE_SEAT")
            self.assertEqual(payload.payloadJson.seatStateBefore, "AVAILABLE")
            self.assertEqual(payload.payloadJson.seatStateAfter, "RESERVED")

    def test_process_incoming_replicated_event_without_conflict_returns_ack(self) -> None:
        incoming_payload = ReplicateEventRequest(
            distributedEventId="EVENT-REMOTE-001",
            eventType="SEAT_RESERVED",
            entityType="Seat",
            entityId="SEAT-010",
            flightId="FLIGHT-010",
            seatId="SEAT-010",
            reservationId="RESERVATION-010",
            ticketId="",
            passengerId="PASSENGER-010",
            originNodeId="NODE_2",
            targetNodeId="NODE_1",
            lamportTime=1,
            vectorClock=[0, 1, 0],
            physicalTimestamp=1710000000000,
            payloadJson={
                "operation": "RESERVE_SEAT",
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
        )

        evaluation = self.service.process_incoming_replicated_event(
            payload=incoming_payload,
            request_id="REQ-20260407-000001",
            existing_local_event=None,
        )

        self.assertEqual(evaluation.decision, "ACK")
        self.assertTrue(evaluation.apply_incoming_event)
        self.assertIsNotNone(evaluation.ack_request)
        self.assertIsNone(evaluation.reject_request)
        self.assertEqual(evaluation.incoming_event.originNodeId, "NODE_2")
        self.assertEqual(evaluation.incoming_event.targetNodeId, "NODE_1")
        self.assertEqual(evaluation.incoming_event.seatId, "SEAT-010")

    def test_process_incoming_replicated_event_conflict_local_wins_and_remote_is_rejected(self) -> None:
        local_event = self.service.create_local_event(
            event_type="SEAT_RESERVED",
            entity_type="Seat",
            entity_id="SEAT-020",
            flight_id="FLIGHT-020",
            seat_id="SEAT-020",
            operation_name="RESERVE_SEAT",
            payload_json={
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
            passenger_id="PASSENGER-LOCAL",
            reservation_id="RESERVATION-LOCAL",
        )

        incoming_payload = ReplicateEventRequest(
            distributedEventId="EVENT-REMOTE-020",
            eventType="SEAT_RESERVED",
            entityType="Seat",
            entityId="SEAT-020",
            flightId="FLIGHT-020",
            seatId="SEAT-020",
            reservationId="RESERVATION-REMOTE",
            ticketId="",
            passengerId="PASSENGER-REMOTE",
            originNodeId="NODE_2",
            targetNodeId="NODE_1",
            lamportTime=1,
            vectorClock=[0, 1, 0],
            physicalTimestamp=1710000000020,
            payloadJson={
                "operation": "RESERVE_SEAT",
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
        )

        evaluation = self.service.process_incoming_replicated_event(
            payload=incoming_payload,
            request_id="REQ-20260407-000020",
            existing_local_event=local_event,
        )

        self.assertEqual(evaluation.decision, "REJECT")
        self.assertFalse(evaluation.apply_incoming_event)
        self.assertIsNone(evaluation.ack_request)
        self.assertIsNotNone(evaluation.reject_request)
        self.assertEqual(evaluation.reject_request.reasonCode, "SEAT_ALREADY_RESERVED")
        self.assertEqual(evaluation.incoming_event.seatId, "SEAT-020")

    def test_process_incoming_replicated_event_conflict_incoming_wins_and_is_acked(self) -> None:
        # Advance local clocks so the local event becomes logically "later"
        for _ in range(4):
            self.service.lamport_clock.tick()
            self.service.vector_clock.tick()

        local_event = self.service.create_local_event(
            event_type="SEAT_RESERVED",
            entity_type="Seat",
            entity_id="SEAT-030",
            flight_id="FLIGHT-030",
            seat_id="SEAT-030",
            operation_name="RESERVE_SEAT",
            payload_json={
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
            passenger_id="PASSENGER-LOCAL",
            reservation_id="RESERVATION-LOCAL",
        )

        incoming_payload = ReplicateEventRequest(
            distributedEventId="EVENT-REMOTE-030",
            eventType="SEAT_RESERVED",
            entityType="Seat",
            entityId="SEAT-030",
            flightId="FLIGHT-030",
            seatId="SEAT-030",
            reservationId="RESERVATION-REMOTE",
            ticketId="",
            passengerId="PASSENGER-REMOTE",
            originNodeId="NODE_2",
            targetNodeId="NODE_1",
            lamportTime=1,
            vectorClock=[0, 1, 0],
            physicalTimestamp=1710000000030,
            payloadJson={
                "operation": "RESERVE_SEAT",
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
        )

        evaluation = self.service.process_incoming_replicated_event(
            payload=incoming_payload,
            request_id="REQ-20260407-000030",
            existing_local_event=local_event,
        )

        self.assertEqual(evaluation.decision, "ACK")
        self.assertTrue(evaluation.apply_incoming_event)
        self.assertIsNotNone(evaluation.ack_request)
        self.assertIsNone(evaluation.reject_request)
        self.assertEqual(evaluation.incoming_event.originNodeId, "NODE_2")


if __name__ == "__main__":
    def test_finalize_distributed_operation_waits_for_peer_acks(self) -> None:
        event = self.service.create_local_event(
            event_type="SEAT_RESERVED",
            entity_type="Seat",
            entity_id="SEAT-040",
            flight_id="FLIGHT-040",
            seat_id="SEAT-040",
            operation_name="RESERVE_SEAT",
            payload_json={
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
            passenger_id="PASSENGER-040",
            reservation_id="RESERVATION-040",
        )

        def register_acks_later() -> None:
            time.sleep(0.1)
            ack1 = AckRequest(
                distributedEventId=event.id,
                sourceNodeId="NODE_2",
                targetNodeId="NODE_1",
                decision="ACK",
                lamportTime=2,
                vectorClock=[0, 2, 0],
                physicalTimestamp=1710000000100,
            )
            self.service.register_ack_locally(payload=ack1, request_id="REQ-ACK-1")
            time.sleep(0.06)
            ack2 = AckRequest(
                distributedEventId=event.id,
                sourceNodeId="NODE_3",
                targetNodeId="NODE_1",
                decision="ACK",
                lamportTime=3,
                vectorClock=[0, 2, 1],
                physicalTimestamp=1710000000160,
            )
            self.service.register_ack_locally(payload=ack2, request_id="REQ-ACK-2")

        thread = threading.Thread(target=register_acks_later, daemon=True)
        thread.start()

        result = self.service.finalize_distributed_operation(
            request_id="REQ-WAIT-ACKS",
            event=event,
            operation_name="reserve_seat",
            operation_started_at_ms=int(time.time() * 1000),
            wait_for_peer_acks=True,
        )

        thread.join(timeout=1.0)
        self.assertTrue(result.confirmed)
        self.assertEqual(result.ack_count, 2)


if __name__ == "__main__":
    unittest.main()