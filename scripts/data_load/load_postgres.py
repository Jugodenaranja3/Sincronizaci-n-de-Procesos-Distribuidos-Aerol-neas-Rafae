"""
Carga inicial en PostgreSQL (NODE_1 o NODE_2): vuelos, aristas de ruta, normalización,
validación de aeronaves y generación de asientos.

Dataset oficial de vuelos: `data/02 - Practica 3 Dataset Flights.csv` (por defecto).
Matrices en `data/input/` son opcionales: solo sobreescriben costes para pares que existan en CSV y en el dataset.

Uso (desde la raíz del repo):
  python scripts/data_load/load_postgres.py --postgres-url postgresql+psycopg://arp:arp_dev_secret@localhost:5432/arp_node1
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

DEFAULT_FLIGHTS_CSV = ROOT / "data" / "02 - Practica 3 Dataset Flights.csv"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--postgres-url", default=os.environ.get("POSTGRES_URL"))
    p.add_argument("--flights-csv", type=Path, default=DEFAULT_FLIGHTS_CSV)
    p.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "input",
        help="Carpeta con matrices opcionales (cost_matrix_*.csv, time_matrix.csv)",
    )
    args = p.parse_args()
    if not args.postgres_url:
        print("Indique POSTGRES_URL o --postgres-url")
        sys.exit(1)

    if not args.flights_csv.exists():
        print(f"No existe el CSV de vuelos: {args.flights_csv}")
        sys.exit(1)

    os.environ["POSTGRES_URL"] = args.postgres_url

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.backend_data.csv_load import fill_route_edges_for_loaded_flights, load_flights
    from app.backend_data.database import clear_db_cache
    from app.backend_data.models import Base
    from app.backend_data.normalization import normalize_future_flights_to_scheduled
    from app.backend_data.seat_seeding import seed_seats_all_flights
    from app.backend_data.validation_aircraft import run_operational_validations
    from app.settings import clear_config_cache

    clear_config_cache()
    clear_db_cache()

    engine = create_engine(args.postgres_url, pool_pre_ping=True)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        n_flights = load_flights(session, args.flights_csv, replace=True)
        matrix_dir = args.input if args.input.exists() else None
        n_edges = fill_route_edges_for_loaded_flights(session, matrix_dir)
        normalize_future_flights_to_scheduled(session)
        issues = run_operational_validations(session)
        for issue in issues[:50]:
            print(f"[validacion] {issue.kind}: {issue.detail}")
        if len(issues) > 50:
            print(f"[validacion] ... y {len(issues) - 50} incidencias mas")
        n_seats = seed_seats_all_flights(session)
        session.commit()

    print(f"OK: flights={n_flights}, route_edges={n_edges}, seats_inserted={n_seats}, issues={len(issues)}")


if __name__ == "__main__":
    main()
