# Runbook (desarrollo local)

## Requisitos

- Docker Desktop
- Python 3.12+
- Node 20+ (para frontend)

## 1. Bases de datos

En la raíz del repositorio:

```bash
docker compose up -d
```

Esperar a que los healthchecks de Postgres y Mongo estén verdes.

## 2. Entorno Python

```bash
cd apps/backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

En la raíz del repo, copiar `.env.example` a `.env` y ajustar URLs si hace falta.

## 3. Carga de datos

El archivo de vuelos oficial es `data/02 - Practica 3 Dataset Flights.csv` (valor por defecto de los scripts). Las matrices bajo `data/input/` son **opcionales** (ver `data/input/README.md`).

Desde la **raíz** del repositorio (con el venv activo), usar el orquestador unificado:

```bash
python scripts/data_load/load_all.py
```

Esto recrea el esquema y carga los ~60k vuelos en `arp_node1`, `arp_node2` y Mongo (`arp_node3`).

## 4. Comprobar conectividad

```bash
python scripts/checks/ping_databases.py
```

## 5. API

```bash
cd apps/backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Salud: `GET http://127.0.0.1:8000/health`
- Ping API (envelope estándar): `GET http://127.0.0.1:8000/api/v1/ping`
- Búsqueda de vuelos (ejemplo): `GET "http://127.0.0.1:8000/api/v1/flights/search?origin=ATL&destination=LON&limit=20"`
- Detalle de vuelo: `GET http://127.0.0.1:8000/api/v1/flights/{flightId}`
- Mapa de asientos: `GET http://127.0.0.1:8000/api/v1/flights/{flightId}/seats`
- Crear reserva: `POST http://127.0.0.1:8000/api/v1/reservations`
- Comprar ticket: `POST http://127.0.0.1:8000/api/v1/tickets/purchase`
- Cancelar reserva: `POST http://127.0.0.1:8000/api/v1/reservations/{reservationId}/cancel`

También se puede usar la documentación interactiva de FastAPI:

- Abrir `http://127.0.0.1:8000/docs` en el navegador.
- Probar `GET /api/v1/ping` y `GET /api/v1/flights/search` con **Try it out**.

## 6. Frontend

```bash
cd apps/frontend
npm install
npm run dev
```

El proxy de Vite reenvía `/health` y `/api` al backend en el puerto 8000.

## Tres nodos en una laptop (cuando el equipo lo requiera)

Levantar tres procesos `uvicorn` con `NODE_ID`, base de datos y puerto distintos (tabla orientativa en `documentacion.md`). Mientras no exista sync runtime, cada instancia es independiente.
