"""
Purpose:
Implementar comparación causal y detección de concurrencia entre eventos
usando vector clocks.

Owner:
Persona 3 - Sync Logic

Inputs:
- vector clocks
- DistributedEvent

Outputs:
- relación causal entre dos eventos
- detección de concurrencia

Dependencies:
- typing
- apps.backend.app.sync_logic.distributed_event

Config keys used:
- Ninguna

Related endpoints:
- Será consumido indirectamente por sync_runtime

Related entities:
- DistributedEvent

Common errors:
- vector clocks inválidos
- comparar vectores de distinto tamaño
"""

from typing import List
from apps.backend.app.sync_logic.distributed_event import DistributedEvent


RELATION_BEFORE = "BEFORE"
RELATION_AFTER = "AFTER"
RELATION_CONCURRENT = "CONCURRENT"
RELATION_EQUAL = "EQUAL"


def _validate_vector_clock(clock: List[int]) -> None:
    if not isinstance(clock, list):
        raise ValueError("vectorClock must be a list")
    if len(clock) != 3:
        raise ValueError("vectorClock must have exactly 3 positions")
    if any((not isinstance(v, int) or v < 0) for v in clock):
        raise ValueError("vectorClock values must be non-negative integers")


def compare_vector_clocks(clock_a: List[int], clock_b: List[int]) -> str:
    _validate_vector_clock(clock_a)
    _validate_vector_clock(clock_b)

    a_leq_b = all(a <= b for a, b in zip(clock_a, clock_b))
    b_leq_a = all(b <= a for a, b in zip(clock_a, clock_b))

    a_lt_b = any(a < b for a, b in zip(clock_a, clock_b))
    b_lt_a = any(b < a for a, b in zip(clock_a, clock_b))

    if a_leq_b and a_lt_b:
        return RELATION_BEFORE

    if b_leq_a and b_lt_a:
        return RELATION_AFTER

    if clock_a == clock_b:
        return RELATION_EQUAL

    return RELATION_CONCURRENT


def happens_before(event_a: DistributedEvent, event_b: DistributedEvent) -> bool:
    return compare_vector_clocks(event_a.vectorClock, event_b.vectorClock) == RELATION_BEFORE


def happens_after(event_a: DistributedEvent, event_b: DistributedEvent) -> bool:
    return compare_vector_clocks(event_a.vectorClock, event_b.vectorClock) == RELATION_AFTER


def are_concurrent(event_a: DistributedEvent, event_b: DistributedEvent) -> bool:
    return compare_vector_clocks(event_a.vectorClock, event_b.vectorClock) == RELATION_CONCURRENT


def are_equal_in_causality(event_a: DistributedEvent, event_b: DistributedEvent) -> bool:
    return compare_vector_clocks(event_a.vectorClock, event_b.vectorClock) == RELATION_EQUAL