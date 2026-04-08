"""
Purpose:
Pruebas unitarias del desempate oficial y la resolución lógica de conflicto
sobre el mismo asiento.

Owner:
Persona 3 - Sync Logic

Inputs:
- DistributedEvent simulados

Outputs:
- validación del ganador, perdedor y rechazo lógico del conflicto

Dependencies:
- unittest
- apps.backend.app.sync_logic.distributed_event
- apps.backend.app.sync_logic.conflict_resolution

Config keys used:
- Ninguna

Related endpoints:
- Ninguno directo

Related entities:
- DistributedEvent

Common errors:
- usar eventos no concurrentes en el desempate
- probar conflictos sobre asientos distintos
"""

import unittest

from apps.backend.app.sync_logic.distributed_event import DistributedEvent
from apps.backend.app.sync_logic.conflict_resolution import (
    compare_by_tiebreaker,
    choose_winner_for_concurrent_events,
    events_are_incompatible_for_same_seat,
    resolve_seat_conflict,
)


def build_event(
    event_id: str,
    node_id: str,
    lamport: int,
    vector_clock: list[int],
    event_type: str = "SEAT_RESERVED",
    seat_id: str = "SEAT-001",
    flight_id: str = "FLIGHT-001",
    passenger_id: str = "PASSENGER-001",
) -> DistributedEvent:
    return DistributedEvent(
        id=event_id,
        eventType=event_type,
        entityType="Seat",
        entityId=seat_id,
        flightId=flight_id,
        seatId=seat_id,
        reservationId="RESERVATION-001" if event_type == "SEAT_RESERVED" else "",
        ticketId="TICKET-001" if event_type == "SEAT_SOLD" else "",
        passengerId=passenger_id,
        originNodeId=node_id,
        lamportTime=lamport,
        vectorClock=vector_clock,
        physicalTimestamp=1776200100000,
        payloadJson={"operation": event_type},
    )


class TestConflictResolution(unittest.TestCase):
    def test_tiebreaker_lower_lamport_wins(self):
        event_a = build_event("EVENT-001", "NODE_2", 3, [2, 0, 0])
        event_b = build_event("EVENT-002", "NODE_1", 5, [0, 2, 0])

        self.assertEqual(compare_by_tiebreaker(event_a, event_b), -1)

        winner, loser = choose_winner_for_concurrent_events(event_a, event_b)
        self.assertEqual(winner.id, "EVENT-001")
        self.assertEqual(loser.id, "EVENT-002")

    def test_tiebreaker_lower_node_id_wins_when_lamport_ties(self):
        event_a = build_event("EVENT-003", "NODE_1", 5, [3, 0, 0])
        event_b = build_event("EVENT-004", "NODE_2", 5, [0, 3, 0])

        self.assertEqual(compare_by_tiebreaker(event_a, event_b), -1)

        winner, loser = choose_winner_for_concurrent_events(event_a, event_b)
        self.assertEqual(winner.originNodeId, "NODE_1")
        self.assertEqual(loser.originNodeId, "NODE_2")

    def test_tiebreaker_lower_event_id_wins_when_lamport_and_node_tie(self):
        event_a = build_event("EVENT-005", "NODE_1", 5, [3, 0, 0])
        event_b = build_event("EVENT-010", "NODE_1", 5, [0, 3, 0])

        self.assertEqual(compare_by_tiebreaker(event_a, event_b), -1)

        winner, loser = choose_winner_for_concurrent_events(event_a, event_b)
        self.assertEqual(winner.id, "EVENT-005")
        self.assertEqual(loser.id, "EVENT-010")

    def test_error_if_events_are_not_concurrent(self):
        event_a = build_event("EVENT-011", "NODE_1", 2, [1, 0, 0])
        event_b = build_event("EVENT-012", "NODE_2", 3, [1, 1, 0])

        with self.assertRaises(ValueError):
            choose_winner_for_concurrent_events(event_a, event_b)

    def test_incompatible_same_seat_assignment_events(self):
        event_a = build_event(
            "EVENT-020",
            "NODE_1",
            4,
            [3, 0, 0],
            event_type="SEAT_RESERVED",
            passenger_id="PASSENGER-001",
        )
        event_b = build_event(
            "EVENT-021",
            "NODE_2",
            4,
            [0, 3, 0],
            event_type="SEAT_SOLD",
            passenger_id="PASSENGER-002",
        )

        self.assertTrue(events_are_incompatible_for_same_seat(event_a, event_b))

    def test_same_passenger_reserve_to_sale_is_not_conflict(self):
        event_a = build_event(
            "EVENT-022",
            "NODE_1",
            2,
            [1, 0, 0],
            event_type="SEAT_RESERVED",
            passenger_id="PASSENGER-777",
        )
        event_b = build_event(
            "EVENT-023",
            "NODE_1",
            3,
            [2, 0, 0],
            event_type="SEAT_SOLD",
            passenger_id="PASSENGER-777",
        )

        self.assertFalse(events_are_incompatible_for_same_seat(event_a, event_b))

    def test_resolve_concurrent_double_assignment(self):
        event_a = build_event(
            "EVENT-030",
            "NODE_1",
            4,
            [3, 0, 0],
            event_type="SEAT_RESERVED",
            passenger_id="PASSENGER-001",
        )
        event_b = build_event(
            "EVENT-031",
            "NODE_2",
            5,
            [0, 3, 0],
            event_type="SEAT_RESERVED",
            passenger_id="PASSENGER-002",
        )

        result = resolve_seat_conflict(event_a, event_b)

        self.assertEqual(result.winner.id, "EVENT-030")
        self.assertEqual(result.loser.id, "EVENT-031")
        self.assertTrue(result.rejectLoser)
        self.assertEqual(result.winnerStatus, "RESOLVED")
        self.assertEqual(result.loserStatus, "REJECTED")
        self.assertEqual(result.reasonCode, "SEAT_ALREADY_RESERVED")

    def test_refund_pending_blocks_new_assignment(self):
        event_a = build_event(
            "EVENT-040",
            "NODE_1",
            3,
            [2, 0, 0],
            event_type="TICKET_REFUND_REQUESTED",
            passenger_id="PASSENGER-001",
        )
        event_b = build_event(
            "EVENT-041",
            "NODE_2",
            4,
            [0, 2, 0],
            event_type="SEAT_SOLD",
            passenger_id="PASSENGER-999",
        )

        result = resolve_seat_conflict(event_a, event_b)

        self.assertEqual(result.winner.id, "EVENT-040")
        self.assertEqual(result.loser.id, "EVENT-041")
        self.assertEqual(result.reasonCode, "SEAT_REFUND_PENDING")
        self.assertTrue(result.rejectLoser)

    def test_error_if_seats_are_different(self):
        event_a = build_event("EVENT-050", "NODE_1", 4, [3, 0, 0], seat_id="SEAT-001")
        event_b = build_event("EVENT-051", "NODE_2", 4, [0, 3, 0], seat_id="SEAT-999")

        with self.assertRaises(ValueError):
            resolve_seat_conflict(event_a, event_b)


if __name__ == "__main__":
    unittest.main()