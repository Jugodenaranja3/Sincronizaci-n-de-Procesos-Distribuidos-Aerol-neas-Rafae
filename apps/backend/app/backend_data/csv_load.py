"""Carga de CSV oficiales hacia modelos SQLAlchemy (PostgreSQL)."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import Airport, Flight, Passenger, Reservation, RouteEdge, Seat, Ticket
from .time_utils import parse_iso_to_utc_ms
from config.app_settings import (
    PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION,
)


def _read_matrix(path: Path) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            o = (row.get("originAirportCode") or row.get("origin") or "").strip()
            d = (row.get("destinationAirportCode") or row.get("destination") or "").strip()
            v = row.get("value") or row.get("cost") or row.get("minutes")
            if not o or not d or v is None or v == "":
                continue
            out[(o, d)] = int(float(v))
    return out


def _csv_fieldnames(path: Path) -> list[str]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [str(x).strip() for x in (reader.fieldnames or [])]


def _norm_row(row: dict[str, str | None]) -> dict[str, str]:
    return {str(k).strip(): (v or "").strip() for k, v in row.items()}


def practica_row_dep_utc_ms(date_s: str, time_s: str) -> int:
    """Dataset práctica: flight_date MM/DD/YY + flight_time H:MM (interpretado en UTC)."""
    base = datetime.strptime(date_s.strip(), "%m/%d/%y").replace(tzinfo=timezone.utc)
    time_s = time_s.strip()
    parts = time_s.split(":")
    h = int(parts[0])
    m = int(parts[1]) if len(parts) > 1 else 0
    dt = base.replace(hour=h, minute=m, second=0, microsecond=0)
    return int(dt.timestamp() * 1000)


def ensure_airport(session: Session, code: str) -> None:
    code = code.strip()
    if not code:
        return
    exists = session.scalars(select(Airport).where(Airport.code == code)).first()
    if exists:
        return
    session.add(
        Airport(
            id=uuid4(),
            code=code,
            city_name="*",
            country_code="ZZ",
            utc_offset_minutes=0,
            is_active=True,
        )
    )


def ensure_airports_bulk(session: Session, codes: set[str]) -> None:
    clean_codes = {c.strip() for c in codes if c and c.strip()}
    if not clean_codes:
        return

    existing_codes = {
        row[0]
        for row in session.execute(
            select(Airport.code).where(Airport.code.in_(clean_codes))
        ).all()
    }
    missing_codes = clean_codes - existing_codes
    if not missing_codes:
        return

    session.bulk_insert_mappings(
        Airport,
        [
            {
                "id": uuid4(),
                "code": code,
                "city_name": "*",
                "country_code": "ZZ",
                "utc_offset_minutes": 0,
                "is_active": True,
            }
            for code in sorted(missing_codes)
        ],
    )


def fill_route_edges_from_matrices(session: Session, matrix_input_dir: Path | None) -> int:
    """
    Genera RouteEdge exclusivamente desde las matrices de coste y tiempo.

    Reglas:
    - Un par (origen, destino) es una ruta directa si y solo si aparece en
      AMBOS cost_matrix_economy.csv y cost_matrix_first_class.csv.
    - Celdas vacías en cualquier matrix = sin ruta directa = no se crea arista.
    - origin == destination nunca produce una arista.
    - No se usan valores sintéticos de fallback; las matrices son la única fuente.
    - Si matrix_input_dir es None o los CSV no existen, no se generan aristas.
    """
    if matrix_input_dir is None:
        session.execute(delete(RouteEdge))
        return 0

    econ_p = matrix_input_dir / "cost_matrix_economy.csv"
    first_p = matrix_input_dir / "cost_matrix_first_class.csv"
    t_p = matrix_input_dir / "time_matrix.csv"

    if not all(p.exists() for p in (econ_p, first_p, t_p)):
        session.execute(delete(RouteEdge))
        return 0

    econ = _read_matrix(econ_p)
    first = _read_matrix(first_p)
    tmap = _read_matrix(t_p)

    direct_pairs = sorted(
        (o, d)
        for (o, d) in set(econ) & set(first)
        if o != d
    )

    session.execute(delete(RouteEdge))
    count = 0
    for (o, d) in direct_pairs:
        ensure_airport(session, o)
        ensure_airport(session, d)
        session.add(
            RouteEdge(
                id=uuid4(),
                origin_airport_code=o,
                destination_airport_code=d,
                economy_base_cost=econ[(o, d)],
                first_class_base_cost=first[(o, d)],
                duration_minutes=tmap.get((o, d)),
            )
        )
        count += 1
    return count


# Keep the old name as an alias so existing callers continue to work
# without changes; both names call the same implementation.
fill_route_edges_for_loaded_flights = fill_route_edges_from_matrices


def _clear_flight_dependents(session: Session) -> None:
    session.execute(delete(Reservation))
    session.execute(delete(Ticket))
    session.execute(delete(Seat))
    session.execute(delete(Flight))


def _load_flights_practica(session: Session, flights_path: Path, *, replace: bool, batch_size: int = 2500) -> int:
    if replace:
        _clear_flight_dependents(session)

    count = 0
    batch: list[dict] = []
    airports: set[str] = set()
    with flights_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            r = _norm_row(row)
            origin = r.get("origin", "").strip()
            dest = r.get("destination", "").strip()
            fd = r.get("flight_date", "").strip()
            ft = r.get("flight_time", "").strip()
            if not origin or not dest or not fd or not ft:
                continue
            dep_ms = practica_row_dep_utc_ms(fd, ft)
            status = (r.get("status") or "SCHEDULED").strip()
            aid = r.get("aircraft_id", "").strip()
            reg = (f"AID-{aid}" if aid else None) if PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION else None
            fleet_id = aid or None
            code = f"ARP{idx:07d}"
            airports.add(origin)
            airports.add(dest)
            batch.append(
                {
                    "id": uuid4(),
                    "flight_code": code,
                    "scheduled_departure_utc_ms": dep_ms,
                    "origin_airport_code": origin,
                    "destination_airport_code": dest,
                    "status": status,
                    "aircraft_registration": reg,
                    "aircraft_fleet_id": fleet_id,
                }
            )
            count += 1

    ensure_airports_bulk(session, airports)

    for i in range(0, len(batch), batch_size):
        session.bulk_insert_mappings(Flight, batch[i : i + batch_size], render_nulls=True)
        session.flush()

    return count


def _flight_dep_utc_ms(row: dict[str, str]) -> int:
    if row.get("scheduledDepartureDateTimeUtcMs"):
        return int(float(row["scheduledDepartureDateTimeUtcMs"]))
    iso = row.get("scheduledDepartureDateTime") or row.get("scheduledDeparture")
    if not iso:
        raise ValueError("Fila de vuelo sin tiempo: use scheduledDepartureDateTimeUtcMs o scheduledDepartureDateTime")
    return parse_iso_to_utc_ms(iso)


def _load_flights_legacy(session: Session, flights_path: Path, *, replace: bool, batch_size: int = 2500) -> int:
    if replace:
        _clear_flight_dependents(session)

    count = 0
    batch: list[dict] = []
    airports: set[str] = set()
    with flights_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            r = _norm_row(row)
            code = (r.get("flightCode") or r.get("flight_code") or "").strip()
            origin = (r.get("originAirportCode") or r.get("origin") or "").strip()
            dest = (r.get("destinationAirportCode") or r.get("destination") or "").strip()
            if not code or not origin or not dest:
                continue
            airports.add(origin)
            airports.add(dest)
            dep_ms = _flight_dep_utc_ms(r)
            status = (r.get("status") or "SCHEDULED").strip()
            reg = r.get("aircraftRegistration") or r.get("aircraft_registration") or ""
            reg = reg.strip() or None
            batch.append(
                {
                    "id": uuid4(),
                    "flight_code": code,
                    "scheduled_departure_utc_ms": dep_ms,
                    "origin_airport_code": origin,
                    "destination_airport_code": dest,
                    "status": status,
                    "aircraft_registration": reg,
                }
            )
            count += 1

    ensure_airports_bulk(session, airports)

    for i in range(0, len(batch), batch_size):
        session.bulk_insert_mappings(Flight, batch[i : i + batch_size], render_nulls=True)
        session.flush()

    return count


def load_flights(session: Session, flights_path: Path, replace: bool = True) -> int:
    fields = _csv_fieldnames(flights_path)
    if "flight_date" in fields and "flight_time" in fields and "aircraft_id" in fields:
        return _load_flights_practica(session, flights_path, replace=replace)
    return _load_flights_legacy(session, flights_path, replace=replace)


def load_passengers_from_csv(
    session: Session,
    csv_path: Path,
    *,
    batch_size: int = 500,
) -> int:
    """Load passengers from a CSV file into the passengers table.

    Expected CSV columns
    --------------------
    passport_number   required  unique passenger identifier (e.g. "AB123456")
    full_name         required  display name (e.g. "Jane Doe")
    email             optional  contact e-mail; leave blank or omit column if unknown

    Idempotency
    -----------
    Passengers already present in the DB (matched by passport_number) are skipped.
    Running this function multiple times against the same or overlapping CSV files
    is safe — it never duplicates or overwrites existing passenger records.

    Returns the count of *newly inserted* passengers.

    CSV format notes
    ----------------
    - UTF-8 encoding (BOM-tolerant via utf-8-sig)
    - Comma-separated; first row must be a header row
    - Blank email cells are stored as NULL
    - Rows with empty passport_number or full_name are silently skipped
    """
    # Load the complete set of existing passport numbers once to avoid
    # per-row SELECT queries inside the loop.
    existing: set[str] = {
        row[0]
        for row in session.execute(
            select(Passenger.passport_number)
        ).all()
    }

    inserted = 0
    batch: list[Passenger] = []

    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            r = _norm_row(row)
            passport = r.get("passport_number", "").strip()
            full_name = r.get("full_name", "").strip()
            if not passport or not full_name:
                continue
            if passport in existing:
                continue
            email_raw = r.get("email", "").strip()
            batch.append(
                Passenger(
                    id=uuid4(),
                    passport_number=passport,
                    full_name=full_name,
                    email=email_raw if email_raw else None,
                )
            )
            existing.add(passport)  # guard against duplicates within the same CSV
            inserted += 1
            if len(batch) >= batch_size:
                session.add_all(batch)
                session.flush()
                batch.clear()

    if batch:
        session.add_all(batch)
        session.flush()

    return inserted
