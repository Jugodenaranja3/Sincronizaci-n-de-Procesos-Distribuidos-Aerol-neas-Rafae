"""
Purpose:
Implementar el reloj lógico de Lamport para los 3 nodos del sistema distribuido.

Owner:
Persona 3 - Sync Logic

Inputs:
- node_id: identificador del nodo (NODE_1, NODE_2, NODE_3)
- remote_time: tiempo Lamport recibido desde otro nodo

Outputs:
- valor actual del reloj lógico
- nuevo tiempo lógico tras evento local o recepción remota

Dependencies:
- dataclasses

Config keys used:
- Ninguna

Related endpoints:
- Será consumido indirectamente por sync_runtime

Related entities:
- DistributedEvent

Common errors:
- usar node_id inválido
- recibir tiempos negativos
"""

from dataclasses import dataclass

VALID_NODE_IDS = {"NODE_1", "NODE_2", "NODE_3"}


@dataclass
class LamportClock:
    node_id: str
    time: int = 0

    def __post_init__(self) -> None:
        if self.node_id not in VALID_NODE_IDS:
            raise ValueError(f"Invalid node_id: {self.node_id}")
        if self.time < 0:
            raise ValueError("Lamport time cannot be negative")

    def tick(self) -> int:
        self.time += 1
        return self.time

    def send_timestamp(self) -> int:
        return self.time

    def update_from_remote(self, remote_time: int) -> int:
        if remote_time < 0:
            raise ValueError("Remote Lamport time cannot be negative")
        self.time = max(self.time, remote_time) + 1
        return self.time

    def current_time(self) -> int:
        return self.time