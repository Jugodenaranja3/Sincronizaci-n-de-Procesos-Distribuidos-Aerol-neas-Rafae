# Sistema distribuido � Aerol�neas Rafael Pab�n

Backend **FastAPI** + **PostgreSQL 16** (dos instancias) + **MongoDB 7**, con frontend **React + Vite**.

## Inicio r�pido

1. `docker compose up -d`
2. Copiar `.env.example` ? `.env`
3. Crear venv en `apps/backend`, instalar `requirements.txt`
4. Ejecutar carga de datos unificada: `python scripts/data_load/load_all.py`
5. `cd apps/backend && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`

## Documentaci�n

- Especificaci�n completa: `documentacion.md`
- Alcance Persona 1 y 2: `docs/trabajo-persona-1-y-2.md`
- Ejecuci�n: `docs/runbook.md`
- Configurables: `docs/configurables.md`

## Estructura principal

- `apps/backend/app/backend_data` � datos y persistencia (P1)
- `apps/backend/app/backend_business` � negocio y API p�blica (P2)
- `apps/backend/app/sync_logic` � sync l�gica (P3)
- `apps/backend/app/sync_runtime` � sync runtime (P4)
- `apps/frontend` � UI
- `config/` � `app_settings.py` (constantes oficiales)
- `data/02 - Practica 3 Dataset Flights.csv` � vuelos (carga por defecto)
- `data/input/` � matrices opcionales (coste/tiempo)

## Conexiones a bases de datos (desarrollo)

Todas las credenciales son **solo para entorno local de práctica**.

- PostgreSQL NODE_1 (arp_node1)
	- Host: `localhost`
	- Puerto: `5432`
	- Usuario: `arp`
	- Password: `arp_dev_secret`
	- Base de datos: `arp_node1`

- PostgreSQL NODE_2 (arp_node2)
	- Host: `localhost`
	- Puerto: `5433`
	- Usuario: `arp`
	- Password: `arp_dev_secret`
	- Base de datos: `arp_node2`

- MongoDB NODE_3 (arp_node3)
	- URI: `mongodb://localhost:27017`
	- Base de datos: `arp_node3`

Para inicializar los datos (60k vuelos + matrices) en los tres nodos, usar el script `python scripts/data_load/load_all.py` desde la raíz del repositorio.
