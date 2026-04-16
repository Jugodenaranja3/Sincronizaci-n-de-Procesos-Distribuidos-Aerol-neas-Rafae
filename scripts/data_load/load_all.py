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

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Añadir rutas al sys.path para permitir importaciones de la aplicación
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

# Importaciones de la lógica de negocio y datos
from app.backend_data.csv_load import (
    fill_route_edges_for_loaded_flights,
    load_flights,
    load_passengers_from_csv,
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
DEFAULT_PASSENGERS_CSV = DEFAULT_INPUT_DIR / "passengers.csv"


def load_postgres_node(
    postgres_url: str,
    flights_csv: Path,
    input_dir: Path | None,
    passengers_csv: Path | None,
    *,
    node_id: str,
    run_validations: bool = True,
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

        issues = []
        if run_validations:
            print("Ejecutando validaciones de consistencia operativa...")
            issues = run_operational_validations(session)
            for issue in issues[:10]:  # Mostrar solo una muestra de los problemas
                print(f"[validacion] {issue.kind}: {issue.detail}")
            if len(issues) > 10:
                print(f"[validacion] ... y {len(issues) - 10} incidencias mas")
        else:
            print("Validaciones omitidas en este nodo (modo rapido).")

        print("Generando asientos para todos los vuelos...")
        n_seats = seed_seats_all_flights(session)

        n_passengers = 0
        if passengers_csv is not None and passengers_csv.exists():
            print("Cargando pasajeros desde CSV...")
            n_passengers = load_passengers_from_csv(session, passengers_csv)
        else:
            print("Pasajeros omitidos: no se encontro passengers.csv.")

        print("Registrando topología de nodos distribuidos...")
        n_nodes = seed_distributed_nodes_pg(session)
        print(f"  {n_nodes} nodos insertados en distributed_nodes.")

        session.commit()

    print(
        f"OK: {n_flights} vuelos, {n_edges} aristas, {n_seats} asientos, {n_passengers} pasajeros, "
        f"{n_normalized} normalizados, {len(issues)} incidencias."
    )
    print(f"--- Carga finalizada en nodo PostgreSQL: {postgres_url.split('@')[-1]} ---")


def _pg_conn_from_url(url: str) -> dict[str, str | int | None]:
    u = make_url(url)
    return {
        "host": u.host or "localhost",
        "port": int(u.port or 5432),
        "user": u.username,
        "password": u.password,
        "database": u.database,
    }


def clone_postgres_node(source_url: str, target_url: str, *, jobs: int = 4) -> bool:
    """Clona completamente NODE_1 -> NODE_2 usando pg_dump/pg_restore.

    Retorna False si no hay herramientas CLI disponibles para que el caller
    pueda hacer fallback al cargado normal del nodo destino.
    """
    pg_dump_bin = shutil.which("pg_dump")
    pg_restore_bin = shutil.which("pg_restore")
    if not pg_dump_bin or not pg_restore_bin:
        print(
            "No se encontro pg_dump/pg_restore en PATH; se usara carga directa para NODE_2. "
            "En Windows agrega C:\\Program Files\\PostgreSQL\\<version>\\bin al PATH para habilitar clonado rapido."
        )
        return False

    src = _pg_conn_from_url(source_url)
    dst = _pg_conn_from_url(target_url)
    dump_path = ""
    try:
        with tempfile.NamedTemporaryFile(prefix="arp_node1_", suffix=".dump", delete=False) as tmp:
            dump_path = tmp.name

        src_env = os.environ.copy()
        if src.get("password"):
            src_env["PGPASSWORD"] = str(src["password"])

        dump_cmd = [
            pg_dump_bin,
            "-Fc",
            "--no-owner",
            "--no-privileges",
            "-h",
            str(src["host"]),
            "-p",
            str(src["port"]),
            "-U",
            str(src["user"]),
            "-d",
            str(src["database"]),
            "-f",
            dump_path,
        ]
        subprocess.run(dump_cmd, check=True, env=src_env)

        dst_env = os.environ.copy()
        if dst.get("password"):
            dst_env["PGPASSWORD"] = str(dst["password"])

        restore_cmd = [
            pg_restore_bin,
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "-j",
            str(max(1, jobs)),
            "-h",
            str(dst["host"]),
            "-p",
            str(dst["port"]),
            "-U",
            str(dst["user"]),
            "-d",
            str(dst["database"]),
            dump_path,
        ]
        subprocess.run(restore_cmd, check=True, env=dst_env)
        print("Clonado rapido NODE_1 -> NODE_2 completado.")
        return True
    except Exception as exc:
        print(f"Clonado rapido fallo: {exc}. Se usara fallback de carga directa para NODE_2.")
        return False
    finally:
        if dump_path:
            try:
                os.remove(dump_path)
            except OSError:
                pass


def load_mongo_node(
    flights_csv: Path,
    input_dir: Path | None,
    passengers_csv: Path | None,
) -> None:
    """Carga y prepara el nodo MongoDB."""
    print("--- Iniciando carga en nodo MongoDB ---")
    counts = seed_mongo_from_inputs(
        flights_path=flights_csv,
        matrix_input_dir=input_dir,
        passengers_path=passengers_csv,
        wipe=True,
    )
    print(
        f"OK: {counts.get('flights', 0)} vuelos y "
        f"{counts.get('matrices_total', 0)} matrices cargadas en MongoDB. "
        f"Pasajeros: {counts.get('passengers', 0)}."
    )

    print("Registrando topología de nodos distribuidos en MongoDB...")
    n_nodes = seed_distributed_nodes_mongo()
    print(f"  {n_nodes} nodos insertados en distributed_nodes.")

    print("--- Carga finalizada en nodo MongoDB ---")


def main() -> None:
    """Punto de entrada principal del script."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--no-clone-node2-from-node1",
        action="store_true",
        help="Desactiva el clonado rapido NODE_1 -> NODE_2 y carga ambos nodos directamente.",
    )
    parser.add_argument(
        "--skip-validations",
        action="store_true",
        help="Omite validaciones operativas para acelerar carga inicial.",
    )
    parser.add_argument(
        "--allow-missing-passengers",
        action="store_true",
        help="Permite continuar si falta data/input/passengers.csv.",
    )
    args = parser.parse_args()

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

    if not DEFAULT_INPUT_DIR.exists():
        print(f"Error: No se encontro directorio de input: {DEFAULT_INPUT_DIR}")
        sys.exit(1)

    required_matrix_files = [
        DEFAULT_INPUT_DIR / "cost_matrix_economy.csv",
        DEFAULT_INPUT_DIR / "cost_matrix_first_class.csv",
        DEFAULT_INPUT_DIR / "time_matrix.csv",
    ]
    missing_matrix = [str(p) for p in required_matrix_files if not p.exists()]
    if missing_matrix:
        print("Error: faltan archivos de matrices requeridos:")
        for p in missing_matrix:
            print(f" - {p}")
        sys.exit(1)

    passengers_csv: Path | None = DEFAULT_PASSENGERS_CSV
    if not DEFAULT_PASSENGERS_CSV.exists():
        if args.allow_missing_passengers:
            passengers_csv = None
            print("Advertencia: passengers.csv no encontrado; se omite carga de pasajeros.")
        else:
            print(f"Error: No se encontro passengers.csv en {DEFAULT_PASSENGERS_CSV}")
            print("Use --allow-missing-passengers para continuar sin pasajeros.")
            sys.exit(1)

    input_dir = DEFAULT_INPUT_DIR

    try:
        # Cargar NODE_1 primero (fuente de verdad para clonado rapido)
        load_postgres_node(
            POSTGRES_URL_NODE_1,
            DEFAULT_FLIGHTS_CSV,
            input_dir,
            passengers_csv,
            node_id="NODE_1",
            run_validations=not args.skip_validations,
        )
        print("\n")

        use_clone = not args.no_clone_node2_from_node1
        cloned = False
        if use_clone:
            print("Intentando clonado rapido NODE_1 -> NODE_2...")
            cloned = clone_postgres_node(POSTGRES_URL_NODE_1, POSTGRES_URL_NODE_2)

        if not cloned:
            load_postgres_node(
                POSTGRES_URL_NODE_2,
                DEFAULT_FLIGHTS_CSV,
                input_dir,
                passengers_csv,
                node_id="NODE_2",
                run_validations=False,
            )

        print("\n")

        # Cargar datos en el nodo MongoDB
        load_mongo_node(DEFAULT_FLIGHTS_CSV, input_dir, passengers_csv)

    except Exception as e:
        print(f"\nError fatal durante la carga de datos: {e}")
        sys.exit(1)

    print("\n=================================================")
    print("== Carga de datos completada exitosamente   ==")
    print("=================================================")


if __name__ == "__main__":
    main()
