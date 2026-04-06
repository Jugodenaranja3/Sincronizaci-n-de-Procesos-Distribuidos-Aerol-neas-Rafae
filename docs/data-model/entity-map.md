# Mapa de entidades (persistencia)

Relacional en **PostgreSQL** (`apps/backend/app/backend_data/models.py`):

| Entidad | Tabla | Notas |
|---------|-------|--------|
| Airport | `airports` | Códigos únicos; en carga inicial se pueden rellenar ciudad/país a mano. |
| RouteEdge | `route_edges` | Costes economy/first y duración opcional desde matrices CSV. |
| Flight | `flights` | `scheduled_departure_utc_ms` en epoch UTC ms; `aircraft_fleet_id` desde `aircraft_id` del CSV de práctica; `aircraft_registration` opcional (cadena de rutas solo si se habilita en configuración). |
| Seat | `seats` | Generados en carga; estados iniciales según configurables. |
| Passenger | `passengers` | |
| Reservation | `reservations` | `vector_clock_snapshot` JSONB para sync posterior. |
| Ticket | `tickets` | Incluye `flight_id` / `seat_id` para trazabilidad de negocio. |
| DistributedEvent | `distributed_events` | Eventos para replicación (P3/P4); también colección homóloga en Mongo. |

**MongoDB** (nodo 3, `mongo_seed.py`): colecciones `flights`, `cost_matrix_*`, `time_matrix`, `distributed_events` como documentos para demostrar persistencia NoSQL y futura sync.
