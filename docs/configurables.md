# Configurables oficiales

Fuente única en código: `config/app_settings.py`.

| Nombre | Significado |
|--------|-------------|
| `REFUND_PROPAGATION_DELAY_MINUTES` | Retraso máximo configurable para propagación eventual del refund (minutos). |
| `INITIAL_SOLD_PERCENTAGE` | Porcentaje de asientos vendidos al cargar datos iniciales. |
| `INITIAL_RESERVED_PERCENTAGE` | Porcentaje reservado al cargar datos iniciales. |
| `DISTRIBUTED_TIMEOUT_SECONDS` | Timeout para operaciones de consistencia fuerte entre nodos. |
| `ROUTE_PRIMARY_CRITERION` | Criterio principal de rutas (`LOWEST_COST`). |
| `ROUTE_SECONDARY_CRITERION` | Criterio secundario (`LOWEST_TIME`). |
| `DEFAULT_ECONOMY_ROWS` / `DEFAULT_FIRST_CLASS_ROWS` / `DEFAULT_SEATS_PER_ROW` | Layout de cabina para generación de asientos en carga. |
| `SYNTHETIC_ROUTE_ECONOMY_COST` / `SYNTHETIC_ROUTE_FIRST_CLASS_COST` / `SYNTHETIC_ROUTE_DURATION_MINUTES` | Coste/tiempo por defecto de aristas O-D cuando no hay fila en matrices CSV. |
| `SEAT_SEED_MAX_FLIGHTS` | Máximo de vuelos (ordenados por fecha de salida) a los que se generan asientos al cargar; `None` = todos (riesgoso con decenas de miles de vuelos). |
| `PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION` | Si es `True`, copia `aircraft_id` del CSV a `aircraft_registration` como `AID-…` para pruebas de cadena; en el dataset de práctica suele ser `False`. |
| `API_V1_PREFIX` | Prefijo de rutas públicas versionadas (`/api/v1`). |

Variables de entorno (ver `.env.example` y `config/configurables.example.env`):

- `NODE_ID` — `NODE_1`, `NODE_2` o `NODE_3`
- `POSTGRES_URL` — URL SQLAlchemy para nodos 1 y 2 (omitir en nodo 3 si solo Mongo)
- `MONGODB_URL`, `MONGODB_DB_NAME`
- `BACKEND_HOST`, `BACKEND_PORT`
