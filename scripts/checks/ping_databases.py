"""Comprueba conectividad a Postgres (si hay URL) y Mongo. Ejecutar con .env cargado."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from sqlalchemy import create_engine, text

from app.backend_data.database import clear_db_cache, mongo_client
from app.settings import clear_config_cache, get_config


def main() -> None:
    clear_config_cache()
    clear_db_cache()
    cfg = get_config()
    ok = True
    if cfg.postgres_url:
        try:
            eng = create_engine(cfg.postgres_url, pool_pre_ping=True)
            with eng.connect() as c:
                c.execute(text("SELECT 1"))
            print("PostgreSQL: OK")
        except Exception as e:
            print("PostgreSQL: FALLO", e)
            ok = False
    else:
        print("PostgreSQL: omitido (sin POSTGRES_URL)")

    try:
        mongo_client().admin.command("ping")
        print("MongoDB: OK")
    except Exception as e:
        print("MongoDB: FALLO", e)
        ok = False

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
