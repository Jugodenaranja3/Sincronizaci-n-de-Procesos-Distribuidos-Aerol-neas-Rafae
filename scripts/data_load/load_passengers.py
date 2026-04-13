"""
Load passengers from a CSV file into both PostgreSQL nodes (NODE_1 and NODE_2).

Expected input file: data/input/passengers.csv

Expected CSV columns:
    passport_number   required  unique passenger identifier
    full_name         required  display name
    email             optional  contact e-mail (leave blank if unknown)

The operation is idempotent: passengers already present in the DB are skipped;
only new passport numbers are inserted.  Running this script multiple times
against the same file is safe.

Usage (from the repo root):
    python scripts/data_load/load_passengers.py

Or targeting a specific CSV:
    python scripts/data_load/load_passengers.py --passengers-csv data/input/passengers.csv
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

DEFAULT_PASSENGERS_CSV = ROOT / "data" / "input" / "passengers.csv"


def load_for_node(postgres_url: str, passengers_csv: Path, node_label: str) -> int:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.backend_data.csv_load import load_passengers_from_csv

    print(f"--- {node_label}: {postgres_url.split('@')[-1]} ---")
    engine = create_engine(postgres_url, pool_pre_ping=True)
    with Session(engine) as session:
        n = load_passengers_from_csv(session, passengers_csv)
        session.commit()
    print(f"    {n} passengers inserted.")
    return n


def main() -> None:
    p = argparse.ArgumentParser(description="Load passenger CSV into both PostgreSQL nodes.")
    p.add_argument(
        "--passengers-csv",
        type=Path,
        default=DEFAULT_PASSENGERS_CSV,
        help=f"Path to passengers CSV (default: {DEFAULT_PASSENGERS_CSV})",
    )
    p.add_argument("--node1-url", default=os.environ.get("POSTGRES_URL_NODE_1"))
    p.add_argument("--node2-url", default=os.environ.get("POSTGRES_URL_NODE_2"))
    args = p.parse_args()

    if not args.passengers_csv.exists():
        print(f"ERROR: passengers CSV not found: {args.passengers_csv}")
        print()
        print("Place the file at data/input/passengers.csv and re-run.")
        print("Required columns: passport_number, full_name, email (optional)")
        sys.exit(1)

    # Import after path setup
    from app.backend_data.database import clear_db_cache
    from app.settings import POSTGRES_URL_NODE_1, POSTGRES_URL_NODE_2, clear_config_cache

    clear_config_cache()
    clear_db_cache()

    node1_url = args.node1_url or POSTGRES_URL_NODE_1
    node2_url = args.node2_url or POSTGRES_URL_NODE_2

    print("=" * 55)
    print("== Loading passengers from CSV ==")
    print("=" * 55)
    print(f"Input file: {args.passengers_csv}")
    print()

    total = 0
    if node1_url:
        total += load_for_node(node1_url, args.passengers_csv, "NODE_1")
    else:
        print("[SKIP] NODE_1 — POSTGRES_URL_NODE_1 not configured")

    if node2_url:
        total += load_for_node(node2_url, args.passengers_csv, "NODE_2")
    else:
        print("[SKIP] NODE_2 — POSTGRES_URL_NODE_2 not configured")

    print()
    print(f"Done. Total passengers inserted across nodes: {total}")


if __name__ == "__main__":
    main()
