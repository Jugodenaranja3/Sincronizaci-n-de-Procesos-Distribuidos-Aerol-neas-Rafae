# Scripts de carga de datos

| Script | Descripción |
|--------|----------------|
| `load_all.py` | Punto de entrada recomendado. Orquesta la carga **completa** de datos: recrea el esquema en `arp_node1` y `arp_node2`, importa los ~60k vuelos desde `data/02 - Practica 3 Dataset Flights.csv`, genera `route_edges`, normaliza estados, ejecuta validaciones, crea asientos y luego replica los mismos vuelos y matrices en MongoDB (`arp_node3`). |
| `load_postgres.py` | Versión focalizada para **un solo nodo Postgres** (se deja como herramienta auxiliar / debugging). |
| `load_mongo.py` | Versión focalizada solo a MongoDB (nodo 3). |

Uso típico (desde la raíz del repo):

- `python scripts/data_load/load_all.py`

Efectos esperados tras una ejecución exitosa:

- `arp_node1` (Postgres puerto 5432): tabla `flights` con **60000** filas; misma cantidad de vuelos que el CSV.
- `arp_node2` (Postgres puerto 5433): copia lógica idéntica a `arp_node1` (mismos 60000 vuelos, mismas `route_edges`, mismos asientos).
- `arp_node3` (MongoDB): colección `flights` con los mismos 60000 vuelos y colecciones de matrices (si existen los CSV en `data/input/`).

Nota de eficiencia: leer el CSV dos veces (una por cada nodo Postgres) es suficiente para el tamaño del dataset de la práctica; simula una carga inicial independiente en cada nodo. Para un entorno real podría usarse replicación nativa de Postgres o `pg_dump/pg_restore`, pero se sale del alcance de esta práctica.

Detalle operativo adicional: `docs/runbook.md`.
