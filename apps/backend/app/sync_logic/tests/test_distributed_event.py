"""
Purpose:
Pruebas unitarias para la estructura DistributedEvent.

Owner:
Persona 3 - Sync Logic

Inputs:
- payloads simulados de eventos distribuidos

Outputs:
- validación de creación, serialización y validaciones básicas

Dependencies:
- unittest
- apps.backend.app.sync_logic.distributed_event

Config keys used:
- Ninguna

Related endpoints:
- Ninguno directo

Related entities:
- DistributedEvent

Common errors:
- vectorClock inválido
- nodeId inválido
- eventType inválido
"""

import unittest
from apps.backend.app.sync_logic.distributed_event import DistributedEvent


class TestDistributedEvent(unittest.TestCase):
    def build_event(self) -> DistributedEvent:
        return DistributedEvent(
            id="EVENT-001",
            eventType="SEAT_RESERVED",
            entityType="Seat",
            entityId="SEAT-001",
            flightId="FLIGHT-001",
            seatId="SEAT-001",
            reservationId="RESERVATION-001",
            ticketId="",
            passengerId="PASSENGER-001",
            originNodeId="NODE_1",
            targetNodeId="NODE_2",
            lamportTime=12,
            vectorClock=[12, 4, 7],
            physicalTimestamp=1776200100000,
            payloadJson={
                "operation": "RESERVE_SEAT",
                "seatStateBefore": "AVAILABLE",
                "seatStateAfter": "RESERVED",
            },
            eventStatus="CREATED",
            conflictFlag=False,
            conflictResolutionNote="",
        )

    def test_create_valid_event(self):
        event = self.build_event()
        self.assertEqual(event.id, "EVENT-001")
        self.assertEqual(event.eventType, "SEAT_RESERVED")
        self.assertEqual(event.vectorClock, [12, 4, 7])

    def test_to_dict(self):
        event = self.build_event()
        data = event.to_dict()
        self.assertEqual(data["id"], "EVENT-001")
        self.assertEqual(data["originNodeId"], "NODE_1")
        self.assertEqual(data["vectorClock"], [12, 4, 7])

    def test_from_dict(self):
        raw = {
            "id": "EVENT-002",
            "eventType": "SEAT_SOLD",
            "entityType": "Seat",
            "entityId": "SEAT-010",
            "flightId": "FLIGHT-050",
            "seatId": "SEAT-010",
            "reservationId": "",
            "ticketId": "TICKET-001",
            "passengerId": "PASSENGER-090",
            "originNodeId": "NODE_2",
            "targetNodeId": "NODE_3",
            "lamportTime": 6,
            "vectorClock": [2, 6, 1],
            "physicalTimestamp": 1776200200000,
            "payloadJson": {"operation": "BUY_SEAT"},
            "eventStatus": "APPLIED_LOCAL",
            "conflictFlag": False,
            "conflictResolutionNote": "",
        }
        event = DistributedEvent.from_dict(raw)
        self.assertEqual(event.eventType, "SEAT_SOLD")
        self.assertEqual(event.targetNodeId, "NODE_3")

    def test_invalid_event_type(self):
        with self.assertRaises(ValueError):
            DistributedEvent(
                id="EVENT-003",
                eventType="INVALID_EVENT",
                entityType="Seat",
                entityId="SEAT-001",
                flightId="FLIGHT-001",
                seatId="SEAT-001",
                reservationId="",
                ticketId="",
                passengerId="PASSENGER-001",
                originNodeId="NODE_1",
                lamportTime=1,
                vectorClock=[1, 0, 0],
                physicalTimestamp=1,
            )

    def test_invalid_origin_node(self):
        with self.assertRaises(ValueError):
            DistributedEvent(
                id="EVENT-004",
                eventType="SEAT_RESERVED",
                entityType="Seat",
                entityId="SEAT-001",
                flightId="FLIGHT-001",
                seatId="SEAT-001",
                reservationId="",
                ticketId="",
                passengerId="PASSENGER-001",
                originNodeId="NODE_X",
                lamportTime=1,
                vectorClock=[1, 0, 0],
                physicalTimestamp=1,
            )

    def test_invalid_vector_clock(self):
        with self.assertRaises(ValueError):
            DistributedEvent(
                id="EVENT-005",
                eventType="SEAT_RESERVED",
                entityType="Seat",
                entityId="SEAT-001",
                flightId="FLIGHT-001",
                seatId="SEAT-001",
                reservationId="",
                ticketId="",
                passengerId="PASSENGER-001",
                originNodeId="NODE_1",
                lamportTime=1,
                vectorClock=[1, 0],
                physicalTimestamp=1,
            )

    def test_affects_same_seat_true(self):
        event_a = self.build_event()
        event_b = DistributedEvent(
            id="EVENT-006",
            eventType="SEAT_SOLD",
            entityType="Seat",
            entityId="SEAT-001",
            flightId="FLIGHT-001",
            seatId="SEAT-001",
            reservationId="",
            ticketId="TICKET-001",
            passengerId="PASSENGER-002",
            originNodeId="NODE_2",
            lamportTime=15,
            vectorClock=[12, 5, 7],
            physicalTimestamp=1776200200000,
        )
        self.assertTrue(event_a.affects_same_seat(event_b))

    def test_affects_same_seat_false(self):
        event_a = self.build_event()
        event_b = DistributedEvent(
            id="EVENT-007",
            eventType="SEAT_SOLD",
            entityType="Seat",
            entityId="SEAT-009",
            flightId="FLIGHT-001",
            seatId="SEAT-009",
            reservationId="",
            ticketId="TICKET-009",
            passengerId="PASSENGER-009",
            originNodeId="NODE_2",
            lamportTime=20,
            vectorClock=[12, 6, 7],
            physicalTimestamp=1776200300000,
        )
        self.assertFalse(event_a.affects_same_seat(event_b))


if __name__ == "__main__":
    unittest.main()