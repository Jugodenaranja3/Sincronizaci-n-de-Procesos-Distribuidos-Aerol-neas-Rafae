"""
Carga inicial en MongoDB (NODE_3): vuelos (mismo CSV que Postgres) y matrices opcionales.

Uso:
  python scripts/data_load/load_mongo.py
Variables: MONGODB_URL, MONGODB_DB_NAME (ver .env.example)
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
    p.add_argument("--flights-csv", type=Path, default=Path(os.environ.get("FLIGHTS_CSV", DEFAULT_FLIGHTS_CSV)))
    p.add_argument("--input", type=Path, default=ROOT / "data" / "input")
    args = p.parse_args()

    from app.backend_data.database import clear_db_cache
    from app.backend_data.mongo_seed import seed_mongo_from_inputs
    from app.settings import clear_config_cache

    clear_config_cache()
    clear_db_cache()

    matrix_dir = args.input if args.input.exists() else None
    counts = seed_mongo_from_inputs(args.flights_csv, matrix_dir, wipe=True)
    print("OK mongo:", counts)


if __name__ == "__main__":
    main()
