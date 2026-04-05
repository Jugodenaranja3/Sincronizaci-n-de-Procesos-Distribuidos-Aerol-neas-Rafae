"""
Purpose:
Implementar el reloj vectorial fijo de 3 posiciones para los nodos NODE_1, NODE_2 y NODE_3.

Owner:
Persona 3 - Sync Logic

Inputs:
- node_id: identificador del nodo
- clock: lista opcional con 3 enteros
- remote_clock: reloj vectorial recibido

Outputs:
- reloj vectorial actualizado
- serialización y deserialización del vector

Dependencies:
- dataclasses
- typing

Config keys used:
- Ninguna

Related endpoints:
- Será consumido indirectamente por sync_runtime

Related entities:
- DistributedEvent

Common errors:
- node_id inválido
- reloj con tamaño incorrecto
- valores negativos
"""

from dataclasses import dataclass, field
from typing import List


NODE_INDEX = {
    "NODE_1": 0,
    "NODE_2": 1,
    "NODE_3": 2,
}


@dataclass
class VectorClock:
    node_id: str
    clock: List[int] = field(default_factory=lambda: [0, 0, 0])

    def __post_init__(self) -> None:
        if self.node_id not in NODE_INDEX:
            raise ValueError(f"Invalid node_id: {self.node_id}")
        self._validate_clock(self.clock)

    @staticmethod
    def _validate_clock(clock: List[int]) -> None:
        if len(clock) != 3:
            raise ValueError("Vector clock must have exactly 3 positions")
        if any(value < 0 for value in clock):
            raise ValueError("Vector clock values cannot be negative")

    def tick(self) -> List[int]:
        idx = NODE_INDEX[self.node_id]
        self.clock[idx] += 1
        return self.current_clock()

    def update_from_remote(self, remote_clock: List[int]) -> List[int]:
        self._validate_clock(remote_clock)

        merged = [
            max(local_value, remote_value)
            for local_value, remote_value in zip(self.clock, remote_clock)
        ]
        self.clock = merged

        idx = NODE_INDEX[self.node_id]
        self.clock[idx] += 1
        return self.current_clock()

    def current_clock(self) -> List[int]:
        return list(self.clock)

    def serialize(self) -> List[int]:
        return list(self.clock)

    @classmethod
    def deserialize(cls, node_id: str, raw_clock: List[int]) -> "VectorClock":
        cls._validate_clock(raw_clock)
        return cls(node_id=node_id, clock=list(raw_clock))