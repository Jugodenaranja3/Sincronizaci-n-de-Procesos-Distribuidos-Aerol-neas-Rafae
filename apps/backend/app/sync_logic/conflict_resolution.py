"""
Purpose:
Implementar el desempate oficial y la resolución lógica de conflictos sobre
el mismo asiento, evitando doble asignación.

Owner:
Persona 3 - Sync Logic

Inputs:
- dos DistributedEvent

Outputs:
- evento ganador
- evento perdedor
- resultado formal de resolución de conflicto

Dependencies:
- dataclasses
- apps.backend.app.sync_logic.distributed_event
- apps.backend.app.sync_logic.event_ordering

Config keys used:
- Ninguna

Related endpoints:
- Será consumido indirectamente por sync_runtime

Related entities:
- DistributedEvent
- Seat
- Reservation
- Ticket

Common errors:
- intentar resolver conflicto con eventos que no afectan el mismo asiento
- usar esta lógica sobre casos no incompatibles
"""

from dataclasses import dataclass

from apps.backend.app.sync_logic.distributed_event import DistributedEvent
from apps.backend.app.sync_logic.event_ordering import (
    RELATION_AFTER,
    RELATION_BEFORE,
    RELATION_CONCURRENT,
    RELATION_EQUAL,
    are_concurrent,
    compare_vector_clocks,
)


NODE_PRIORITY = {
    "NODE_1": 1,
    "NODE_2": 2,
    "NODE_3": 3,
}

ASSIGNMENT_EVENT_TYPES = {
    "SEAT_RESERVED",
    "SEAT_SOLD",
}

# Events that free a seat — they transition the seat back to an available state.
# A freeing event can never be the source of a double-assignment conflict.
SEAT_FREEING_EVENT_TYPES = {
    "RESERVATION_CANCELLED",
    "TICKET_REFUNDED",
}

SEAT_AFFECTING_EVENT_TYPES = {
    "SEAT_RESERVED",
    "SEAT_SOLD",
    "RESERVATION_CANCELLED",
    "TICKET_REFUND_REQUESTED",
    "TICKET_REFUNDED",
}


@dataclass
class ConflictResolutionResult:
    relation: str
    winner: DistributedEvent
    loser: DistributedEvent
    rejectLoser: bool
    winnerStatus: str
    loserStatus: str
    reasonCode: str
    reasonDetail: str


def compare_by_tiebreaker(event_a: DistributedEvent, event_b: DistributedEvent) -> int:
    """
    Retorna:
    -1 si gana event_a
     1 si gana event_b
     0 si son equivalentes exactos en los criterios
    """

    if event_a.lamportTime < event_b.lamportTime:
        return -1
    if event_a.lamportTime > event_b.lamportTime:
        return 1

    if NODE_PRIORITY[event_a.originNodeId] < NODE_PRIORITY[event_b.originNodeId]:
        return -1
    if NODE_PRIORITY[event_a.originNodeId] > NODE_PRIORITY[event_b.originNodeId]:
        return 1

    if event_a.id < event_b.id:
        return -1
    if event_a.id > event_b.id:
        return 1

    return 0


def choose_winner_for_concurrent_events(
    event_a: DistributedEvent,
    event_b: DistributedEvent,
) -> tuple[DistributedEvent, DistributedEvent]:
    if not (are_concurrent(event_a, event_b) or are_equal_in_causality(event_a, event_b)):
        raise ValueError("Tiebreaker must be used only for concurrent or equal-causal events")

    result = compare_by_tiebreaker(event_a, event_b)

    if result == -1:
        return event_a, event_b

    if result == 1:
        return event_b, event_a

    return event_a, event_b


def is_seat_affecting_event(event: DistributedEvent) -> bool:
    return event.eventType in SEAT_AFFECTING_EVENT_TYPES


def is_assignment_event(event: DistributedEvent) -> bool:
    return event.eventType in ASSIGNMENT_EVENT_TYPES


def is_allowed_same_passenger_transition(
    event_a: DistributedEvent,
    event_b: DistributedEvent,
) -> bool:
    """
    Casos permitidos por negocio para el mismo pasajero y mismo asiento:
      - RESERVE → BUY        (mismo pasajero compra su reserva)
      - SOLD → REFUND_REQ    (mismo pasajero solicita reembolso de su ticket)

    Estas transiciones secuenciales no representan doble asignación.
    """
    same_passenger = (
        event_a.passengerId != ""
        and event_a.passengerId == event_b.passengerId
    )

    event_pair = {event_a.eventType, event_b.eventType}

    allowed_pairs = (
        {"SEAT_RESERVED", "SEAT_SOLD"},
        {"SEAT_SOLD", "TICKET_REFUND_REQUESTED"},
    )

    return same_passenger and event_pair in allowed_pairs


def events_are_incompatible_for_same_seat(
    event_a: DistributedEvent,
    event_b: DistributedEvent,
) -> bool:
    if not event_a.affects_same_seat(event_b):
        return False

    if not is_seat_affecting_event(event_a) or not is_seat_affecting_event(event_b):
        return False

    # Freeing events (cancel, refund-confirm) release the seat back to available.
    # They can never cause a double-assignment conflict with any other event.
    if event_a.eventType in SEAT_FREEING_EVENT_TYPES or event_b.eventType in SEAT_FREEING_EVENT_TYPES:
        return False

    if is_allowed_same_passenger_transition(event_a, event_b):
        return False

    # Two concurrent assignment events targeting the same seat = potential double-assignment.
    if is_assignment_event(event_a) and is_assignment_event(event_b):
        return True

    # A refund-pending block conflicts with any new assignment attempt on the same seat.
    if "TICKET_REFUND_REQUESTED" in {event_a.eventType, event_b.eventType}:
        return True

    return False


def _build_reason_for_winner(winner: DistributedEvent) -> tuple[str, str]:
    if winner.eventType == "SEAT_SOLD":
        return "SEAT_ALREADY_SOLD", "Seat is already sold by winning event"

    if winner.eventType == "SEAT_RESERVED":
        return "SEAT_ALREADY_RESERVED", "Seat is already reserved by winning event"

    if winner.eventType == "TICKET_REFUND_REQUESTED":
        return "SEAT_REFUND_PENDING", "Seat is blocked because refund is pending"

    return "CONFLICT_DETECTED", "Conflicting event lost after distributed resolution"


def resolve_seat_conflict(
    event_a: DistributedEvent,
    event_b: DistributedEvent,
) -> ConflictResolutionResult:
    if not events_are_incompatible_for_same_seat(event_a, event_b):
        raise ValueError("Events do not represent an incompatible same-seat conflict")

    relation = compare_vector_clocks(event_a.vectorClock, event_b.vectorClock)

    if relation == RELATION_BEFORE:
        winner, loser = event_a, event_b
    elif relation == RELATION_AFTER:
        winner, loser = event_b, event_a
    elif relation in {RELATION_CONCURRENT, RELATION_EQUAL}:
        winner, loser = choose_winner_for_concurrent_events(event_a, event_b)
    else:
        raise ValueError("Unknown relation between events")

    reason_code, reason_detail = _build_reason_for_winner(winner)

    return ConflictResolutionResult(
        relation=relation,
        winner=winner,
        loser=loser,
        rejectLoser=True,
        winnerStatus="RESOLVED",
        loserStatus="REJECTED",
        reasonCode=reason_code,
        reasonDetail=reason_detail,
    )