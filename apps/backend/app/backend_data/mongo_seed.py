"""Volcado inicial en MongoDB (nodo 3) a partir del CSV de vuelos y matrices opcionales."""

from __future__ import annotations

import csv
from pathlib import Path

from pymongo import ASCENDING

from app.backend_data.csv_load import _csv_fieldnames, _norm_row, practica_row_dep_utc_ms
from config.app_settings import PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION
from app.backend_data.database import get_mongo_db
from app.backend_data.time_utils import parse_iso_to_utc_ms, utc_now_ms


def _read_flights_docs(path: Path) -> list[dict]:
    fields = _csv_fieldnames(path)
    practica = "flight_date" in fields and "flight_time" in fields and "aircraft_id" in fields
    docs: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if practica:
            for idx, row in enumerate(reader, start=1):
                r = _norm_row(row)
                origin = r.get("origin", "").strip()
                dest = r.get("destination", "").strip()
                fd = r.get("flight_date", "").strip()
                ft = r.get("flight_time", "").strip()
                if not origin or not dest or not fd or not ft:
                    continue
                dep_ms = practica_row_dep_utc_ms(fd, ft)
                aid = r.get("aircraft_id", "").strip()
                reg = (f"AID-{aid}" if aid else None) if PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION else None
                docs.append(
                    {
                        "flightCode": f"ARP{idx:07d}",
                        "scheduledDepartureDateTimeUtcMs": dep_ms,
                        "originAirportCode": origin,
                        "destinationAirportCode": dest,
                        "status": (r.get("status") or "SCHEDULED").strip(),
                        "aircraftRegistration": reg,
                        "aircraftFleetId": aid if aid else None,
                    }
                )
        else:
            for row in reader:
                r = _norm_row(row)
                code = (r.get("flightCode") or "").strip()
                origin = (r.get("originAirportCode") or r.get("origin") or "").strip()
                dest = (r.get("destinationAirportCode") or r.get("destination") or "").strip()
                if not code or not origin or not dest:
                    continue
                if r.get("scheduledDepartureDateTimeUtcMs"):
                    dep_ms = int(float(r["scheduledDepartureDateTimeUtcMs"]))
                else:
                    iso = r.get("scheduledDepartureDateTime") or ""
                    dep_ms = parse_iso_to_utc_ms(iso)
                reg = r.get("aircraftRegistration") or ""
                docs.append(
                    {
                        "flightCode": code,
                        "scheduledDepartureDateTimeUtcMs": dep_ms,
                        "originAirportCode": origin,
                        "destinationAirportCode": dest,
                        "status": (r.get("status") or "SCHEDULED").strip(),
                        "aircraftRegistration": reg.strip() or None,
                    }
                )
    return docs


def _matrix_pairs(path: Path) -> list[dict]:
    out: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            o = (row.get("originAirportCode") or row.get("origin") or "").strip()
            d = (row.get("destinationAirportCode") or row.get("destination") or "").strip()
            v = row.get("value") or row.get("cost") or row.get("minutes")
            if o and d and v not in (None, ""):
                out.append({"originAirportCode": o, "destinationAirportCode": d, "value": int(float(v))})
    return out


def seed_mongo_from_inputs(
    flights_path: Path,
    matrix_input_dir: Path | None = None,
    *,
    wipe: bool = True,
) -> dict[str, int]:
    db = get_mongo_db()
    counts: dict[str, int] = {}
    if wipe:
        for name in ("flights", "cost_matrix_economy", "cost_matrix_first_class", "time_matrix", "distributed_events"):
            db[name].drop()

    if flights_path.exists():
        docs = _read_flights_docs(flights_path)
        if docs:
            for i in range(0, len(docs), 5000):
                db.flights.insert_many(docs[i : i + 5000])
        counts["flights"] = len(docs)
    else:
        counts["flights"] = 0

    if matrix_input_dir is not None:
        for fname, coll in (
            ("cost_matrix_economy.csv", "cost_matrix_economy"),
            ("cost_matrix_first_class.csv", "cost_matrix_first_class"),
            ("time_matrix.csv", "time_matrix"),
        ):
            p = matrix_input_dir / fname
            if p.exists():
                pairs = _matrix_pairs(p)
                if pairs:
                    db[coll].insert_many(pairs)
                counts[coll] = len(pairs)

    db.distributed_events.create_index([("lamportTime", ASCENDING)])
    db.distributed_events.create_index([("originNodeId", ASCENDING), ("eventType", ASCENDING)])

    db.flights.create_index([("flightCode", ASCENDING)])
    db.flights.create_index([("scheduledDepartureDateTimeUtcMs", ASCENDING)])

    counts["seededAtUtcMs"] = utc_now_ms()
    return counts
