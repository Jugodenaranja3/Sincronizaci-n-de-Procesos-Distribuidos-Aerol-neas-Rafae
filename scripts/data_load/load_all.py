"""
Orquesta la carga de datos inicial en todos los nodos de persistencia del sistema
distribuido para asegurar un estado base consistente.

- Nodos PostgreSQL (NODE_1, NODE_2):
  - Carga el dataset de vuelos (`flights`).
  - Crea las aristas de rutas (`route_edges`).
  - Genera los asientos para cada vuelo (`seats`).
  - Normaliza los vuelos futuros al estado `SCHEDULED`.
  - Ejecuta validaciones de consistencia operativa.

- Nodo MongoDB (NODE_3):
  - Carga las matrices de coste y tiempo.
  - Crea la colección de eventos distribuidos (vacía inicialmente).

Uso (desde la raíz del repo):
  python scripts/data_load/load_all.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Añadir rutas al sys.path para permitir importaciones de la aplicación
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Importaciones de la lógica de negocio y datos
from app.backend_data.csv_load import (
    fill_route_edges_for_loaded_flights,
    load_flights,
)
from app.backend_data.database import clear_db_cache
from app.backend_data.models import Base
from app.backend_data.mongo_seed import seed_mongo_from_inputs
from app.backend_data.node_registry import (
    seed_distributed_nodes_mongo,
    seed_distributed_nodes_pg,
)
from app.backend_data.normalization import normalize_future_flights_to_scheduled
from app.backend_data.seat_seeding import seed_seats_all_flights
from app.backend_data.validation_aircraft import run_operational_validations
from app.settings import (
    POSTGRES_URL_NODE_1,
    POSTGRES_URL_NODE_2,
    clear_config_cache,
)

# Rutas a los datos de entrada
DEFAULT_FLIGHTS_CSV = ROOT / "data" / "02 - Practica 3 Dataset Flights.csv"
DEFAULT_INPUT_DIR = ROOT / "data" / "input"


def load_postgres_node(
    postgres_url: str,
    flights_csv: Path,
    input_dir: Path | None,
    *,
    node_id: str,
) -> None:
    """Carga y prepara un nodo PostgreSQL."""
    print(f"--- Iniciando carga en nodo PostgreSQL: {postgres_url.split('@')[-1]} ---")
    if not postgres_url:
        raise ValueError("La URL de PostgreSQL no está configurada.")

    engine = create_engine(postgres_url, pool_pre_ping=True)
    # IMPORTANTE: para entorno de práctica, siempre tiramos y recreamos el esquema
    # para asegurarnos de que la tabla `flights` tenga todas las columnas nuevas
    # (por ejemplo, `aircraft_fleet_id`). En un entorno real usaríamos migraciones.
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        print("Limpiando y cargando vuelos desde CSV...")
        n_flights = load_flights(session, flights_csv, replace=True)

        print("Generando aristas de ruta y aplicando matrices...")
        n_edges = fill_route_edges_for_loaded_flights(session, input_dir)

        print("Normalizando vuelos futuros a 'SCHEDULED'...")
        n_normalized = normalize_future_flights_to_scheduled(session, node_id=node_id)
        print(f"  {n_normalized} vuelos normalizados a SCHEDULED (historial escrito).")

        print("Ejecutando validaciones de consistencia operativa...")
        issues = run_operational_validations(session)
        for issue in issues[:10]:  # Mostrar solo una muestra de los problemas
            print(f"[validacion] {issue.kind}: {issue.detail}")
        if len(issues) > 10:
            print(f"[validacion] ... y {len(issues) - 10} incidencias mas")

        print("Generando asientos para todos los vuelos...")
        n_seats = seed_seats_all_flights(session)

        print("Registrando topología de nodos distribuidos...")
        n_nodes = seed_distributed_nodes_pg(session)
        print(f"  {n_nodes} nodos insertados en distributed_nodes.")

        session.commit()

    print(
        f"OK: {n_flights} vuelos, {n_edges} aristas, {n_seats} asientos, "
        f"{n_normalized} normalizados, {len(issues)} incidencias."
    )
    print(f"--- Carga finalizada en nodo PostgreSQL: {postgres_url.split('@')[-1]} ---")


def load_mongo_node(flights_csv: Path, input_dir: Path | None) -> None:
    """Carga y prepara el nodo MongoDB."""
    print("--- Iniciando carga en nodo MongoDB ---")
    counts = seed_mongo_from_inputs(
        flights_path=flights_csv,
        matrix_input_dir=input_dir,
        wipe=True,
    )
    print(
        f"OK: {counts.get('flights', 0)} vuelos y "
        f"{counts.get('matrices_total', 0)} matrices cargadas en MongoDB."
    )

    print("Registrando topología de nodos distribuidos en MongoDB...")
    n_nodes = seed_distributed_nodes_mongo()
    print(f"  {n_nodes} nodos insertados en distributed_nodes.")

    print("--- Carga finalizada en nodo MongoDB ---")


def main() -> None:
    """Punto de entrada principal del script."""
    print("=================================================")
    print("== Iniciando carga de datos en todos los nodos ==")
    print("=================================================")

    # Limpiar cachés de configuración y bases de datos
    clear_config_cache()
    clear_db_cache()

    # Validar existencia de archivos de datos
    if not DEFAULT_FLIGHTS_CSV.exists():
        print(f"Error: No se encuentra el CSV de vuelos: {DEFAULT_FLIGHTS_CSV}")
        sys.exit(1)

    input_dir = DEFAULT_INPUT_DIR if DEFAULT_INPUT_DIR.exists() else None
    if not input_dir:
        print(f"Advertencia: Directorio de matrices no encontrado en {DEFAULT_INPUT_DIR}")

    try:
        # Cargar datos en los nodos PostgreSQL
        load_postgres_node(POSTGRES_URL_NODE_1, DEFAULT_FLIGHTS_CSV, input_dir, node_id="NODE_1")
        print("\n")
        load_postgres_node(POSTGRES_URL_NODE_2, DEFAULT_FLIGHTS_CSV, input_dir, node_id="NODE_2")
        print("\n")

        # Cargar datos en el nodo MongoDB
        load_mongo_node(DEFAULT_FLIGHTS_CSV, input_dir)

    except Exception as e:
        print(f"\nError fatal durante la carga de datos: {e}")
        sys.exit(1)

    print("\n=================================================")
    print("== Carga de datos completada exitosamente   ==")
    print("=================================================")


if __name__ == "__main__":
    main()
