# Bases de datos (desarrollo local)

Las instancias se levantan con Docker Compose en la raíz del repositorio:

- **PostgreSQL 16** `postgres_node1`: host `localhost`, puerto **5432**, base `arp_node1`, usuario `arp`.
- **PostgreSQL 16** `postgres_node2`: host `localhost`, puerto **5433**, base `arp_node2`, mismo usuario.
- **MongoDB 7** `mongo_node3`: `mongodb://localhost:27017`, base lógica `arp_node3` (nombre configurable por `MONGODB_DB_NAME`).

El esquema relacional lo crea SQLAlchemy al ejecutar los scripts de carga o `create_tables` (ver `docs/runbook.md`).

Mongo almacena colecciones de documentos para el nodo 3 (eventos distribuidos y réplicas de datos de carga; ver `backend_data/mongo_seed.py`).
