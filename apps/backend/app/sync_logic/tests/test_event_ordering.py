"""
Purpose:
Pruebas unitarias para comparación causal y concurrencia entre eventos.

Owner:
Persona 3 - Sync Logic

Inputs:
- DistributedEvent simulados
- vector clocks simulados

Outputs:
- validación de causalidad y concurrencia

Dependencies:
- unittest
- apps.backend.app.sync_logic.distributed_event
- apps.backend.app.sync_logic.event_ordering

Config keys used:
- Ninguna

Related endpoints:
- Ninguno directo

Related entities:
- DistributedEvent

Common errors:
- vectores mal construidos
- imports incorrectos
"""

import unittest

from apps.backend.app.sync_logic.distributed_event import DistributedEvent
from apps.backend.app.sync_logic.event_ordering import (
    RELATION_AFTER,
    RELATION_BEFORE,
    RELATION_CONCURRENT,
    RELATION_EQUAL,
    are_concurrent,
    compare_vector_clocks,
    happens_after,
    happens_before,
)


def build_event(event_id: str, node_id: str, lamport: int, vector_clock: list[int]) -> DistributedEvent:
    return DistributedEvent(
        id=event_id,
        eventType="SEAT_RESERVED",
        entityType="Seat",
        entityId="SEAT-001",
        flightId="FLIGHT-001",
        seatId="SEAT-001",
        reservationId="RESERVATION-001",
        ticketId="",
        passengerId="PASSENGER-001",
        originNodeId=node_id,
        lamportTime=lamport,
        vectorClock=vector_clock,
        physicalTimestamp=1776200100000,
        payloadJson={"operation": "RESERVE_SEAT"},
    )


class TestEventOrdering(unittest.TestCase):
    def test_compare_vector_clocks_before(self):
        relation = compare_vector_clocks([1, 0, 0], [1, 1, 0])
        self.assertEqual(relation, RELATION_BEFORE)

    def test_compare_vector_clocks_after(self):
        relation = compare_vector_clocks([2, 1, 0], [1, 1, 0])
        self.assertEqual(relation, RELATION_AFTER)

    def test_compare_vector_clocks_equal(self):
        relation = compare_vector_clocks([1, 1, 1], [1, 1, 1])
        self.assertEqual(relation, RELATION_EQUAL)

    def test_compare_vector_clocks_concurrent(self):
        relation = compare_vector_clocks([2, 0, 0], [0, 2, 0])
        self.assertEqual(relation, RELATION_CONCURRENT)

    def test_happens_before(self):
        event_a = build_event("EVENT-001", "NODE_1", 2, [1, 0, 0])
        event_b = build_event("EVENT-002", "NODE_2", 3, [1, 1, 0])
        self.assertTrue(happens_before(event_a, event_b))

    def test_happens_after(self):
        event_a = build_event("EVENT-003", "NODE_2", 4, [2, 2, 0])
        event_b = build_event("EVENT-004", "NODE_1", 2, [1, 1, 0])
        self.assertTrue(happens_after(event_a, event_b))

    def test_are_concurrent(self):
        event_a = build_event("EVENT-005", "NODE_1", 5, [3, 0, 0])
        event_b = build_event("EVENT-006", "NODE_2", 5, [0, 3, 0])
        self.assertTrue(are_concurrent(event_a, event_b))

    def test_invalid_vector_clock_size(self):
        with self.assertRaises(ValueError):
            compare_vector_clocks([1, 0], [1, 0, 0])


if __name__ == "__main__":
    unittest.main()