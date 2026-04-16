# Scripts de carga de datos

## Estrategia de seed completa

```
load_all.py          ← carga completa en 1 sola corrida: vuelos + aristas + asientos + pasajeros en los 3 nodos
run_fast_load.ps1    ← helper PowerShell: valida input, detecta pg_dump/pg_restore y ejecuta load_all optimizado
load_passengers.py   ← opcional: recargar solo pasajeros en NODE_1 y NODE_2
reload_route_edges.py ← recarga solo las route_edges sin tocar vuelos ni asientos
```

### Qué carga cada script

| Dato | Script | Control |
|------|--------|---------|
| ~60 000 vuelos | `load_all.py` | siempre carga todos |
| `route_edges` (aristas de ruta) | `load_all.py` o `reload_route_edges.py` | generadas desde `data/input/cost_matrix_*.csv` |
| Asientos iniciales | `load_all.py` via `seed_seats_all_flights` | `SEAT_SEED_MAX_FLIGHTS` en `config/app_settings.py` (por defecto `None` = todos los vuelos) |
| Pasajeros | `load_all.py` | requiere `data/input/passengers.csv` (o `--allow-missing-passengers`) |

### Porcentajes de estado inicial de asientos

Configurados en `config/app_settings.py`:

```python
INITIAL_SOLD_PERCENTAGE     = 73   # ~73 % de los asientos seeded empezarán SOLD
INITIAL_RESERVED_PERCENTAGE = 3    # ~3 % empezarán RESERVED; el resto será AVAILABLE
```

### Subconjunto de vuelos con asientos

Con el valor actual (`SEAT_SEED_MAX_FLIGHTS = None`) todos los vuelos reciben
asientos durante `load_all.py`.

Si necesitas modo liviano, define un entero (por ejemplo `800`) para sembrar
solo los primeros N vuelos por `scheduled_departure_utc_ms` ascendente.

Para aumentar o quitar el límite: editar `SEAT_SEED_MAX_FLIGHTS` en
`config/app_settings.py` y volver a ejecutar `load_all.py`.

---

## Scripts

| Script | Descripción |
|--------|----------------|
| `load_all.py` | Punto de entrada recomendado. Valida archivos de `data/input`, carga `NODE_1` con bulk (incluye pasajeros), intenta clonar `NODE_1 -> NODE_2` con `pg_dump/pg_restore` (modo rapido) y hace fallback automatico a carga directa si no hay CLI. Luego carga MongoDB (`arp_node3`) con bulk (incluye pasajeros). |
| `load_passengers.py` | Carga `data/input/passengers.csv` en NODE_1 y NODE_2. Idempotente. Requiere que `load_all.py` ya haya creado el esquema. |
| `load_postgres.py` | Versión focalizada para **un solo nodo Postgres** (herramienta auxiliar / debugging). |
| `load_mongo.py` | Versión focalizada solo a MongoDB (nodo 3). |
| `reload_route_edges.py` | Recarga solo las `route_edges` desde las matrices CSV sin tocar vuelos, asientos ni MongoDB. |

## Uso típico (orden recomendado)

```bash
# 1. Carga base completa
python scripts/data_load/load_all.py --skip-validations
```

En PowerShell (recomendado en Windows):

```powershell
.\scripts\data_load\run_fast_load.ps1
```

Si ya estás dentro de `scripts/data_load/`, también puedes ejecutar:

```bash
python load_all.py
```

No existe `apps/backend/load_all.py`; el script oficial está en `scripts/data_load/load_all.py`.

## Opciones de aceleración (`load_all.py`)

```bash
# Forzar modo clasico (sin clonado rapido)
python scripts/data_load/load_all.py --no-clone-node2-from-node1

# Omitir validaciones operativas durante la carga inicial
python scripts/data_load/load_all.py --skip-validations

# Permitir continuar aun si falta passengers.csv
python scripts/data_load/load_all.py --allow-missing-passengers
```

## Helper PowerShell (`run_fast_load.ps1`)

```powershell
# Ejecutar carga optimizada (sin validaciones)
.\scripts\data_load\run_fast_load.ps1

# Solo validar prerequisitos (sin ejecutar carga)
.\scripts\data_load\run_fast_load.ps1 -DryRun

# Guardar PATH de PostgreSQL bin en usuario (si se detecta automáticamente)
.\scripts\data_load\run_fast_load.ps1 -PersistPgPathUser

# Ejecutar validaciones operativas también
.\scripts\data_load\run_fast_load.ps1 -RunValidations
```

Notas:
- El clonado rapido requiere `pg_dump` y `pg_restore` en `PATH`.
- Si no estan disponibles, el script cae automaticamente al modo normal.
- En Windows, normalmente están en:
	`C:\\Program Files\\PostgreSQL\\<version>\\bin`
- Por defecto `load_all.py` falla temprano si faltan matrices o passengers.csv.

## Efectos esperados tras `load_all.py`

- `arp_node1` (Postgres puerto 5432): tabla `flights` con **60000** filas; `seats` con filas para todos los vuelos (si `SEAT_SEED_MAX_FLIGHTS=None`).
- `arp_node2` (Postgres puerto 5433): copia lógica idéntica a `arp_node1`.
- `arp_node3` (MongoDB): colección `flights` con los mismos 60000 vuelos y `seats` para el mismo subconjunto configurado en `SEAT_SEED_MAX_FLIGHTS`.

## Formato de `passengers.csv`

Ver `data/input/README.md` para el formato completo.  Resumen rápido:

```csv
passport_number,full_name,email
AB123456,Jane Doe,jane@example.com
CD789012,John Smith,
```

Detalle operativo adicional: `docs/runbook.md`.
