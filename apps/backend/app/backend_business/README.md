# `backend_business` — Persona 2 (negocio y API pública)

Capa de **reglas de negocio**, **búsqueda**, **reservas/compras**, **rutas (Dijkstra/TSP)**, **PDF (ReportLab)** y **endpoints bajo** `config/app_settings.API_V1_PREFIX` (por defecto `/api/v1`).

## Convenciones

- La persistencia y el acceso a BD se hacen a través de **`backend_data`** (sesiones SQLAlchemy, repositorios, modelos).
- Las respuestas JSON deben seguir el envelope del documento oficial: `success`, `message`, `data`, `meta`, `errors`.
- Los valores de negocio configurables se leen **solo** desde `config/app_settings.py` (timeouts de sync, criterios de ruta, etc.), no como literales sueltos.

## Archivos actuales

- `api.py` — Router FastAPI de la API pública; Persona 2 irá añadiendo rutas y servicios en este paquete.
- `services.py` — Servicios de dominio (por ahora, consultas de vuelos).
- `schemas.py` — Esquemas Pydantic y envelope estándar de respuesta.

## Pruebas rápidas de la API (Persona 2)

Con las bases de datos cargadas (`python scripts/data_load/load_all.py`) y el backend levantado:

```bash
cd apps/backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Ejemplos de llamadas principales:

- Ping API (comprobar que la API v1 responde):
	- `GET http://127.0.0.1:8000/api/v1/ping`

- Búsqueda de vuelos por origen/destino:
	- `GET "http://127.0.0.1:8000/api/v1/flights/search?origin=ATL&destination=LON&limit=20"`

- Detalle de vuelo por UUID:
	- `GET http://127.0.0.1:8000/api/v1/flights/{flightId}`

- Mapa de asientos de un vuelo:
	- `GET http://127.0.0.1:8000/api/v1/flights/{flightId}/seats`

- Crear reserva de asiento:
	- `POST http://127.0.0.1:8000/api/v1/reservations`
	- Body ejemplo:

```json
{
  "flightId": "<uuid-vuelo>",
  "seatNumber": "10C",
  "passportNumber": "P1234567",
  "fullName": "Nombre Apellido",
  "email": "correo@example.com"
}
```

- Comprar un asiento / generar ticket PAID:
	- `POST http://127.0.0.1:8000/api/v1/tickets/purchase`
	- Body igual al de reserva (flightId, seatNumber, passport/passenger).

- Cancelar una reserva (libera el asiento si no hay ticket PAID):
	- `POST http://127.0.0.1:8000/api/v1/reservations/{reservationId}/cancel`

- Buscar pasajero por pasaporte:
	- `GET http://127.0.0.1:8000/api/v1/passengers/by-passport?passportNumber=P1234567`

- Crear/obtener pasajero (alta idempotente):
	- `POST http://127.0.0.1:8000/api/v1/passengers`
	- Body ejemplo:

```json
{
  "passportNumber": "P1234567",
  "fullName": "Nombre Apellido",
  "email": "correo@example.com"
}
```

- Listar pasajeros de un vuelo:
	- `GET http://127.0.0.1:8000/api/v1/flights/{flightId}/passengers`

- Rutas óptimas entre aeropuertos:
	- `GET "http://127.0.0.1:8000/api/v1/routes/optimal?origin=ATL&destination=LAX"`

En todos los casos la respuesta sigue el envelope:

```json
{
	"success": true,
	"message": "...",
	"data": [...],
	"meta": { "total": 20 },
	"errors": []
}
```

También se puede probar desde la UI de FastAPI en `http://127.0.0.1:8000/docs` usando **Try it out**.

## Documentación global del alcance P1+P2

Ver `docs/trabajo-persona-1-y-2.md` y `docs/api-index.md`.
