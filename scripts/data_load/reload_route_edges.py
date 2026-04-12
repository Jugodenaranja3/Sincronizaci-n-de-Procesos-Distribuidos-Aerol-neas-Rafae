"""
Regenera las `route_edges` en ambos nodos PostgreSQL Y recarga las colecciones
de matrices en MongoDB (NODE_3) a partir de los CSV en `data/input/`.

NO toca vuelos, asientos, pasajeros, reservas, tickets ni otros datos.

Uso desde la raíz del repositorio:

    python scripts/data_load/reload_route_edges.py

Matrices de entrada (editar antes de ejecutar si es necesario):
    data/input/cost_matrix_economy.csv
    data/input/cost_matrix_first_class.csv
    data/input/time_matrix.csv

Un par (origen, destino) solo genera una arista en PostgreSQL si aparece en
AMBOS archivos de coste.  En MongoDB se recargan los tres archivos directamente
como pares raw (la lógica de intersección es exclusiva de route_edges en PG).

Consistencia NODE_3:
  MongoDB no tiene una tabla `route_edges` derivada.  Almacena las matrices
  originales en las colecciones cost_matrix_economy, cost_matrix_first_class y
  time_matrix.  Este script mantiene esas colecciones sincronizadas con los
  mismos archivos CSV que usan los nodos PostgreSQL, de modo que NODE_3 sirva
  siempre los mismos valores de referencia que los nodos 1 y 2.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.backend_data.csv_load import fill_route_edges_from_matrices
from app.settings import POSTGRES_URL_NODE_1, POSTGRES_URL_NODE_2

INPUT_DIR = ROOT / "data" / "input"

_MATRIX_FILES = {
    "cost_matrix_economy.csv": "cost_matrix_economy",
    "cost_matrix_first_class.csv": "cost_matrix_first_class",
    "time_matrix.csv": "time_matrix",
}


def reload_for_postgres_node(postgres_url: str, node_label: str) -> None:
    print(f"--- Recargando route_edges en {node_label} ({postgres_url.split('@')[-1]}) ---")
    engine = create_engine(postgres_url, pool_pre_ping=True)
    with Session(engine) as session:
        n = fill_route_edges_from_matrices(session, INPUT_DIR)
        session.commit()
    print(f"    {n} aristas generadas.")


def _read_matrix_pairs(path: Path) -> list[dict]:
    """Lee un CSV de matriz y devuelve lista de dicts {originAirportCode, destinationAirportCode, value}."""
    out: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            o = (row.get("originAirportCode") or row.get("origin") or "").strip()
            d = (row.get("destinationAirportCode") or row.get("destination") or "").strip()
            v = row.get("value") or row.get("cost") or row.get("minutes")
            if o and d and v not in (None, ""):
                out.append({"originAirportCode": o, "destinationAirportCode": d, "value": int(float(v))})
    return out


def reload_for_mongo_node() -> None:
    """
    Recarga las tres colecciones de matrices en MongoDB (NODE_3).

    Para cada archivo CSV existente en INPUT_DIR:
      1. Elimina todos los documentos de la colección correspondiente.
      2. Inserta los pares leídos del CSV.

    Esta operación es equivalente a lo que load_all.py hace con seed_mongo_from_inputs(),
    pero solo afecta a las tres colecciones de matrices, sin tocar flights ni otros datos.
    """
    from app.backend_data.database import get_mongo_db

    print("--- Recargando matrices en NODE_3 (MongoDB) ---")
    db = get_mongo_db()
    total = 0

    for fname, coll_name in _MATRIX_FILES.items():
        p = INPUT_DIR / fname
        if not p.exists():
            print(f"    [SKIP] {fname} — archivo no encontrado, colección no actualizada")
            continue
        pairs = _read_matrix_pairs(p)
        coll = db[coll_name]
        coll.delete_many({})
        if pairs:
            coll.insert_many(pairs)
        total += len(pairs)
        print(f"    {coll_name}: {len(pairs)} pares cargados.")

    print(f"    Total matrices MongoDB: {total} pares.")


def main() -> None:
    print("=" * 60)
    print("== Recargando route_edges (PG) + matrices (MongoDB) ==")
    print("=" * 60)
    print(f"Directorio de matrices: {INPUT_DIR}")
    print()

    if POSTGRES_URL_NODE_1:
        reload_for_postgres_node(POSTGRES_URL_NODE_1, "NODE_1")
    else:
        print("[SKIP] NODE_1 — POSTGRES_URL_NODE_1 no configurada")

    if POSTGRES_URL_NODE_2:
        reload_for_postgres_node(POSTGRES_URL_NODE_2, "NODE_2")
    else:
        print("[SKIP] NODE_2 — POSTGRES_URL_NODE_2 no configurada")

    print()
    reload_for_mongo_node()

    print()
    print("Recarga completada.")


if __name__ == "__main__":
    main()
