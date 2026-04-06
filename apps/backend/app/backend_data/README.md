# `backend_data` — Persona 1 (datos y persistencia)

Aquí vive la capa que conecta el backend con **PostgreSQL** (nodos 1 y 2) y **MongoDB** (nodo 3), más la carga y saneamiento de datos.

## Contenido principal

| Módulo | Rol |
|--------|-----|
| `database.py` | Fábrica de sesiones SQLAlchemy y cliente Mongo (`get_session_factory`, `mongo_client`, `get_mongo_db`). |
| `models.py` | Tablas ORM alineadas al modelo oficial (Airport, Flight, Seat, Reservation, Ticket, RouteEdge, DistributedEvent, …). |
| `csv_load.py` | Lectura del CSV de práctica (`flight_date`, `flight_time`, `origin`, `destination`, `aircraft_id`, …), formato legado opcional, y construcción de `RouteEdge` por pares O-D del dataset (con matrices opcionales en `data/input/`). `aircraft_id` → columna `aircraft_fleet_id`; ver `PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION` en `app_settings`. |
| `mongo_seed.py` | Volcado de vuelos y matrices opcionales a colecciones Mongo. |
| `normalization.py` | Normalización de vuelos futuros a estado `SCHEDULED` (salvo terminales). |
| `validation_aircraft.py` | Aeropuertos conocidos y cadena de vuelos por matrícula lógica `AID-{aircraft_id}`. |
| `seat_seeding.py` | Generación inicial de asientos; el número de vuelos afectados lo limita `SEAT_SEED_MAX_FLIGHTS` en `config/app_settings.py`. |
| `time_utils.py` | Epoch UTC en milisegundos. |
| `repositories/` | `BaseRepository` y extensiones futuras consumidas por Persona 2. |

## Dataset de vuelos

Archivo oficial del proyecto: `data/02 - Practica 3 Dataset Flights.csv`. Los scripts `scripts/data_load/load_postgres.py` y `load_mongo.py` lo usan por defecto.

## Dependencias de configuración

- `config/app_settings.py` — costes sintéticos de rutas, tope de vuelos con asientos, porcentajes iniciales, etc.
- Variables de entorno — ver `.env.example` y `docs/configurables.md`.

Persona 2 **no** debe duplicar engines ni modelos; importa sesiones/repositorios desde aquí.
