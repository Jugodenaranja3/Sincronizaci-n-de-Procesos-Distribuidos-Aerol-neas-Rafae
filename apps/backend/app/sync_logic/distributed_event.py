"""
Purpose:
Definir la estructura formal del DistributedEvent para el sistema distribuido
de reservas aéreas.

Owner:
Persona 3 - Sync Logic

Inputs:
- metadatos del evento distribuido
- ids del recurso afectado
- reloj Lamport
- vector clock
- physical timestamp
- payload del evento

Outputs:
- objeto DistributedEvent válido y serializable

Dependencies:
- dataclasses
- typing

Config keys used:
- Ninguna

Related endpoints:
- Será consumido por sync_runtime para replicate / ack / reject

Related entities:
- DistributedEvent
- Seat
- Reservation
- Ticket
- Flight

Common errors:
- eventType inválido
- originNodeId inválido
- vectorClock con tamaño incorrecto
- ids no string
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List


VALID_NODE_IDS = {"NODE_1", "NODE_2", "NODE_3"}

VALID_EVENT_TYPES = {
    "SEAT_RESERVED",
    "SEAT_SOLD",
    "RESERVATION_CANCELLED",
    "TICKET_REFUND_REQUESTED",
    "TICKET_REFUNDED",
    "FLIGHT_STATUS_UPDATED",
    "PASSENGER_CREATED",
}

VALID_EVENT_STATUSES = {
    "CREATED",
    "APPLIED_LOCAL",
    "REPLICATED",
    "APPLIED_REMOTE",
    "REJECTED",
    "CONFLICTED",
    "RESOLVED",
}


def _validate_string_field(field_name: str, value: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")


def _validate_vector_clock(vector_clock: List[int]) -> None:
    if not isinstance(vector_clock, list):
        raise ValueError("vectorClock must be a list")
    if len(vector_clock) != 3:
        raise ValueError("vectorClock must have exactly 3 positions")
    if any((not isinstance(v, int) or v < 0) for v in vector_clock):
        raise ValueError("vectorClock values must be non-negative integers")


@dataclass
class DistributedEvent:
    id: str
    eventType: str
    entityType: str
    entityId: str
    flightId: str
    seatId: str
    reservationId: str
    ticketId: str
    passengerId: str
    originNodeId: str
    lamportTime: int
    vectorClock: List[int]
    physicalTimestamp: int
    payloadJson: Dict[str, Any] = field(default_factory=dict)
    eventStatus: str = "CREATED"
    conflictFlag: bool = False
    conflictResolutionNote: str = ""
    targetNodeId: str = ""

    def __post_init__(self) -> None:
        string_fields = {
            "id": self.id,
            "eventType": self.eventType,
            "entityType": self.entityType,
            "entityId": self.entityId,
            "flightId": self.flightId,
            "seatId": self.seatId,
            "reservationId": self.reservationId,
            "ticketId": self.ticketId,
            "passengerId": self.passengerId,
            "originNodeId": self.originNodeId,
            "eventStatus": self.eventStatus,
            "conflictResolutionNote": self.conflictResolutionNote,
            "targetNodeId": self.targetNodeId,
        }

        if self.eventStatus == "APPLIED":
            self.eventStatus = "APPLIED_REMOTE"

        for field_name, value in string_fields.items():
            _validate_string_field(field_name, value)

        if self.eventType not in VALID_EVENT_TYPES:
            raise ValueError(f"Invalid eventType: {self.eventType}")

        if self.originNodeId not in VALID_NODE_IDS:
            raise ValueError(f"Invalid originNodeId: {self.originNodeId}")

        if self.targetNodeId != "" and self.targetNodeId not in VALID_NODE_IDS:
            raise ValueError(f"Invalid targetNodeId: {self.targetNodeId}")

        if not isinstance(self.lamportTime, int) or self.lamportTime < 0:
            raise ValueError("lamportTime must be a non-negative integer")

        if not isinstance(self.physicalTimestamp, int) or self.physicalTimestamp < 0:
            raise ValueError("physicalTimestamp must be a non-negative integer")

        _validate_vector_clock(self.vectorClock)

        if self.eventStatus not in VALID_EVENT_STATUSES:
            raise ValueError(f"Invalid eventStatus: {self.eventStatus}")

        if not isinstance(self.payloadJson, dict):
            raise ValueError("payloadJson must be a dictionary")

        if not isinstance(self.conflictFlag, bool):
            raise ValueError("conflictFlag must be a boolean")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "eventType": self.eventType,
            "entityType": self.entityType,
            "entityId": self.entityId,
            "flightId": self.flightId,
            "seatId": self.seatId,
            "reservationId": self.reservationId,
            "ticketId": self.ticketId,
            "passengerId": self.passengerId,
            "originNodeId": self.originNodeId,
            "targetNodeId": self.targetNodeId,
            "lamportTime": self.lamportTime,
            "vectorClock": list(self.vectorClock),
            "physicalTimestamp": self.physicalTimestamp,
            "payloadJson": dict(self.payloadJson),
            "eventStatus": self.eventStatus,
            "conflictFlag": self.conflictFlag,
            "conflictResolutionNote": self.conflictResolutionNote,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DistributedEvent":
        return cls(
            id=data["id"],
            eventType=data["eventType"],
            entityType=data["entityType"],
            entityId=data["entityId"],
            flightId=data.get("flightId", ""),
            seatId=data.get("seatId", ""),
            reservationId=data.get("reservationId", ""),
            ticketId=data.get("ticketId", ""),
            passengerId=data.get("passengerId", ""),
            originNodeId=data["originNodeId"],
            targetNodeId=data.get("targetNodeId", ""),
            lamportTime=data["lamportTime"],
            vectorClock=data["vectorClock"],
            physicalTimestamp=data["physicalTimestamp"],
            payloadJson=data.get("payloadJson", {}),
            eventStatus=data.get("eventStatus", "CREATED"),
            conflictFlag=data.get("conflictFlag", False),
            conflictResolutionNote=data.get("conflictResolutionNote", ""),
        )

    def affects_same_seat(self, other: "DistributedEvent") -> bool:
        return (
            self.flightId != ""
            and self.seatId != ""
            and self.flightId == other.flightId
            and self.seatId == other.seatId
        )