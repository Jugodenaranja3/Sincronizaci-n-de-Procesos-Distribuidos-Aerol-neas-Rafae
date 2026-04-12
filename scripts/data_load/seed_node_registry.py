"""
Seed the distributed_nodes registry without touching any other data.

Safe to run on empty databases or already-populated databases — all
operations are idempotent (upsert by node_id / nodeId).

Use this script when:
  - the schema is already applied but the node registry is empty
  - you want to refresh api_base_url values after a config change
  - you do NOT want to re-run the full load_all.py workflow

Usage (from the repository root):
  python scripts/data_load/seed_node_registry.py

Exit codes:
  0  — success
  1  — configuration or connection error
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.backend_data.node_registry import (
    seed_distributed_nodes_mongo,
    seed_distributed_nodes_pg,
)
from app.settings import POSTGRES_URL_NODE_1, POSTGRES_URL_NODE_2, clear_config_cache

clear_config_cache()


def _seed_pg(label: str, postgres_url: str | None) -> None:
    if not postgres_url:
        print(f"  SKIP {label}: URL not configured.")
        return
    engine = create_engine(postgres_url, pool_pre_ping=True)
    with Session(engine) as session:
        n = seed_distributed_nodes_pg(session)
        session.commit()
    status = f"{n} inserted" if n else "already present / updated"
    print(f"  {label}: {status}")


def main() -> None:
    print("=== Seeding distributed_nodes registry ===")

    print("\n[PostgreSQL NODE_1]")
    _seed_pg("NODE_1", POSTGRES_URL_NODE_1)

    print("\n[PostgreSQL NODE_2]")
    _seed_pg("NODE_2", POSTGRES_URL_NODE_2)

    print("\n[MongoDB NODE_3]")
    try:
        n = seed_distributed_nodes_mongo()
        status = f"{n} inserted" if n else "already present / updated"
        print(f"  NODE_3: {status}")
    except Exception as exc:
        print(f"  ERROR: {exc}")
        sys.exit(1)

    print("\n=== Done ===")


if __name__ == "__main__":
    main()
