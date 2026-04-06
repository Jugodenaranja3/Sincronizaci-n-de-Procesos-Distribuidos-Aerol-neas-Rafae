# Índice de API (borrador)

Implementación en `apps/backend/app/backend_business/` (Persona 2).

| Método | Ruta | Estado |
|--------|------|--------|
| GET | `/health` | Implementado (Persona 1) |
| GET | `/api/v1/ping` | Implementado (Persona 2, envelope estándar) |
| GET | `/api/v1/flights/search` | Implementado (búsqueda simple por origen/destino) |
| GET | `/api/v1/flights/{flightId}` | Implementado (detalle por UUID) |
| GET | `/api/v1/flights/{flightId}/seats` | Implementado (mapa de asientos) |
| POST | `/api/v1/reservations` | Implementado (crear reserva de asiento) |
| POST | `/api/v1/reservations/{reservationId}/cancel` | Implementado (cancelación de reserva, libera asiento) |
| POST | `/api/v1/tickets/purchase` | Implementado (compra de asiento \/ ticket PAID) |
| … | (resto Documento 5) | Pendiente |

Las respuestas deberán seguir el envelope: `success`, `message`, `data`, `meta`, `errors`.
