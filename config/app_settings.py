"""
Única fuente de valores configurables oficiales (Documento 7).
Otros módulos deben importar desde aquí, no duplicar literales.
"""

# —— Reembolso eventual ——
REFUND_PROPAGATION_DELAY_MINUTES: int = 15

# —— Estado inicial de asientos (porcentajes 0–100) ——
INITIAL_SOLD_PERCENTAGE: int = 73
INITIAL_RESERVED_PERCENTAGE: int = 3

# —— Sync distribuido ——
DISTRIBUTED_TIMEOUT_SECONDS: int = 10

# —— Rutas óptimas ——
ROUTE_PRIMARY_CRITERION: str = "LOWEST_COST"  # o LOWEST_TIME como secundario
ROUTE_SECONDARY_CRITERION: str = "LOWEST_TIME"

# —— Carga / asientos ——
DEFAULT_ECONOMY_ROWS: int = 8
DEFAULT_FIRST_CLASS_ROWS: int = 2
DEFAULT_SEATS_PER_ROW: int = 6

# Aristas (rutas) para pares origen-destino que no vienen en matrices CSV: costes/tiempo por defecto
SYNTHETIC_ROUTE_ECONOMY_COST: int = 500
SYNTHETIC_ROUTE_FIRST_CLASS_COST: int = 1500
SYNTHETIC_ROUTE_DURATION_MINUTES: int = 180

# Con ~60k vuelos, generar todos los asientos saturaría la BD; limitar vuelos con cabina inicial
SEAT_SEED_MAX_FLIGHTS: int | None = 800

# El CSV de práctica usa `aircraft_id` como identificador de flota, no como matrícula física encadenable.
# Si es False, no se rellena `aircraft_registration` al cargar ese formato (evita miles de falsos positivos en cadena de rutas).
PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION: bool = False

# —— API / app ——
API_V1_PREFIX: str = "/api/v1"
