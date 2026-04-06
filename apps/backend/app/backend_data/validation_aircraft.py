"""Coherencia operativa: cadena de rutas por aeronave y aeropuertos conocidos."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.backend_data.models import Airport, Flight


@dataclass
class AircraftValidationIssue:
    kind: str
    detail: str
    flight_ids: list[UUID]


def validate_airport_codes_exist(session: Session, codes: set[str]) -> list[AircraftValidationIssue]:
    if not codes:
        return []
    existing = set(session.scalars(select(Airport.code).where(Airport.code.in_(codes))).all())
    missing = codes - existing
    if not missing:
        return []
    return [
        AircraftValidationIssue(
            kind="UNKNOWN_AIRPORT",
            detail=f"Códigos IATA/código sin fila en airports: {sorted(missing)}",
            flight_ids=[],
        )
    ]


def validate_aircraft_flight_chains(session: Session) -> list[AircraftValidationIssue]:
    """
    Para cada matrícula, los vuelos ordenados por hora deben encadenar:
    destino del tramo anterior = origen del siguiente (misma aeronave física).
    Vuelos sin matrícula se omiten.
    """
    flights = session.scalars(select(Flight).where(Flight.aircraft_registration.isnot(None))).all()
    by_reg: dict[str, list[Flight]] = defaultdict(list)
    for f in flights:
        reg = (f.aircraft_registration or "").strip()
        if reg:
            by_reg[reg].append(f)

    issues: list[AircraftValidationIssue] = []
    for reg, group in by_reg.items():
        group.sort(key=lambda x: x.scheduled_departure_utc_ms)
        for i in range(len(group) - 1):
            a, b = group[i], group[i + 1]
            if a.destination_airport_code != b.origin_airport_code:
                issues.append(
                    AircraftValidationIssue(
                        kind="AIRCRAFT_CHAIN_BROKEN",
                        detail=(
                            f"Matrícula {reg}: tras vuelo {a.flight_code} "
                            f"({a.origin_airport_code}->{a.destination_airport_code}) "
                            f"el siguiente {b.flight_code} parte de {b.origin_airport_code}"
                        ),
                        flight_ids=[a.id, b.id],
                    )
                )
    return issues


def run_operational_validations(session: Session) -> list[AircraftValidationIssue]:
    codes: set[str] = set()
    for f in session.scalars(select(Flight)).all():
        codes.add(f.origin_airport_code)
        codes.add(f.destination_airport_code)
    issues = validate_airport_codes_exist(session, codes)
    issues.extend(validate_aircraft_flight_chains(session))
    return issues
