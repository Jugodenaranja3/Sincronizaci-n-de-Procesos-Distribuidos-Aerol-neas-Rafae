# Scripts de carga de datos

## Estrategia de seed completa

```
load_all.py          ← carga vuelos + aristas de ruta + asientos en los 3 nodos
load_passengers.py   ← carga pasajeros en NODE_1 y NODE_2 (ejecutar después de load_all.py)
reload_route_edges.py ← recarga solo las route_edges sin tocar vuelos ni asientos
```

### Qué carga cada script

| Dato | Script | Control |
|------|--------|---------|
| ~60 000 vuelos | `load_all.py` | siempre carga todos |
| `route_edges` (aristas de ruta) | `load_all.py` o `reload_route_edges.py` | generadas desde `data/input/cost_matrix_*.csv` |
| Asientos iniciales | `load_all.py` via `seed_seats_all_flights` | `SEAT_SEED_MAX_FLIGHTS` en `config/app_settings.py` limita a los primeros N vuelos por fecha de salida (actualmente 800) |
| Pasajeros | `load_passengers.py` | requiere `data/input/passengers.csv` (ver formato abajo) |

### Porcentajes de estado inicial de asientos

Configurados en `config/app_settings.py`:

```python
INITIAL_SOLD_PERCENTAGE     = 73   # ~73 % de los asientos seeded empezarán SOLD
INITIAL_RESERVED_PERCENTAGE = 3    # ~3 % empezarán RESERVED; el resto será AVAILABLE
```

### Subconjunto de vuelos con asientos

`SEAT_SEED_MAX_FLIGHTS = 800` significa que solo los primeros 800 vuelos (por
`scheduled_departure_utc_ms` ascendente) reciben asientos al cargar.  Los vuelos
restantes (~59 200) existen en la tabla `flights` pero sin filas en `seats`.

Para aumentar o quitar el límite: editar `SEAT_SEED_MAX_FLIGHTS` en
`config/app_settings.py` y volver a ejecutar `load_all.py`.

---

## Scripts

| Script | Descripción |
|--------|----------------|
| `load_all.py` | Punto de entrada recomendado. Recrea el esquema en `arp_node1` y `arp_node2`, importa los ~60k vuelos, genera `route_edges`, normaliza estados, ejecuta validaciones, crea asientos (hasta `SEAT_SEED_MAX_FLIGHTS`) y replica en MongoDB (`arp_node3`). |
| `load_passengers.py` | Carga `data/input/passengers.csv` en NODE_1 y NODE_2. Idempotente. Requiere que `load_all.py` ya haya creado el esquema. |
| `load_postgres.py` | Versión focalizada para **un solo nodo Postgres** (herramienta auxiliar / debugging). |
| `load_mongo.py` | Versión focalizada solo a MongoDB (nodo 3). |
| `reload_route_edges.py` | Recarga solo las `route_edges` desde las matrices CSV sin tocar vuelos, asientos ni MongoDB. |

## Uso típico (orden recomendado)

```bash
# 1. Carga base completa
python scripts/data_load/load_all.py

# 2. Cuando el dataset de pasajeros esté disponible en data/input/passengers.csv
python scripts/data_load/load_passengers.py
```

## Efectos esperados tras `load_all.py`

- `arp_node1` (Postgres puerto 5432): tabla `flights` con **60000** filas; `seats` con filas para los primeros 800 vuelos (≈ 48 000 asientos).
- `arp_node2` (Postgres puerto 5433): copia lógica idéntica a `arp_node1`.
- `arp_node3` (MongoDB): colección `flights` con los mismos 60000 vuelos y colecciones de matrices.

## Formato de `passengers.csv`

Ver `data/input/README.md` para el formato completo.  Resumen rápido:

```csv
passport_number,full_name,email
AB123456,Jane Doe,jane@example.com
CD789012,John Smith,
```

Detalle operativo adicional: `docs/runbook.md`.
