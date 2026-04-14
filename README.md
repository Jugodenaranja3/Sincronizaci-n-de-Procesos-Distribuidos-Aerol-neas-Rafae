# Sistema distribuido  Aerolineas Rafael Pabon

Backend **FastAPI** + **PostgreSQL 16** (dos instancias) + **MongoDB 7**, con frontend **React + Vite**.

## Requisitos

- Docker Desktop
- Python 3.12+
- Node.js 20+ (para el frontend)

## Inicio rápido – backend distribuido (3 nodos + dashboard)

> Este es el flujo recomendado para usar el backend distribuido completo y el dashboard en React.

1. **Levantar las bases de datos**

	Desde la raíz del repositorio:

	```bash
	docker compose up -d
	```

2. **Crear y activar el entorno virtual de backend**

	```bash
	cd apps/backend
	python -m venv .venv
	# Windows PowerShell
	.venv\\Scripts\\Activate.ps1
	# Luego instalar dependencias
	pip install -r requirements.txt
	```

3. **Cargar los datos (vuelos, matrices, pasajeros, etc.)**

	Con el venv activo, desde la **raíz** del repositorio:

	```bash
	python scripts/data_load/load_all.py
	```

4. **Arrancar los 3 nodos backend**

	Con el mismo venv activo, aún en la raíz del repo:

	```bash
	python scripts/run/start_all_nodes.py
	```

	Puertos por defecto:

	- NODE_1 → `http://127.0.0.1:8001`
	- NODE_2 → `http://127.0.0.1:8002`
	- NODE_3 → `http://127.0.0.1:8003`

	Health check rápido (ejemplo):

	- `http://127.0.0.1:8001/health`

5. **Levantar el frontend (React + Vite)**

	En otra terminal:

	```bash
	cd apps/frontend
	npm install
	npm run dev
	```

	Vite se levanta en `http://localhost:5173` y usa el proxy para apuntar a `NODE_1`:

	- `/api` y `/health` → `http://127.0.0.1:8001`

6. **Abrir la UI**

	- Home base: `http://localhost:5173/`
	- Dashboard de empresa: `http://localhost:5173/dashboard`

	El dashboard consume los endpoints de `NODE_1` para:
	- resumen operativo (`/api/v1/dashboard/summary`)
	- lista de vuelos (`/api/v1/dashboard/flights`)
	- detalle + asientos + pasajeros de un vuelo (`/api/v1/flights/{id}` y relacionados)

## Modo simple – backend único en 8000 (opcional)

Para pruebas rápidas sin los 3 nodos, también se puede levantar una única instancia de FastAPI:

1. Seguir los pasos 1–3 anteriores (Docker, venv, `load_all.py`).
2. Ejecutar:

	```bash
	cd apps/backend
	python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
	```

En este modo el backend responde en `http://127.0.0.1:8000`, pero el dashboard de React está configurado para hablar con `NODE_1` (`8001`), así que el flujo recomendado para la demo final es el de **3 nodos**.

## Documentacion

- Especificacion completa: `documentacion.md`
- Alcance Persona 1 y 2: `docs/trabajo-persona-1-y-2.md`
- Ejecucion: `docs/runbook.md`
- Configurables: `docs/configurables.md`

## Estructura principal

- `apps/backend/app/backend_data`  datos y persistencia (P1)
- `apps/backend/app/backend_business`  negocio y API publica (P2)
- `apps/backend/app/sync_logic`  sync logica (P3)
- `apps/backend/app/sync_runtime`  sync runtime (P4)
- `apps/frontend`  UI
- `config/`  `app_settings.py` (constantes oficiales)
- `data/02 - Practica 3 Dataset Flights.csv` vuelos (carga por defecto)
- `data/input/`  matrices opcionales (coste/tiempo)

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
