# Dashboard analytics y endpoints extra

Este documento resume los **endpoints nuevos** creados para enriquecer el dashboard y cómo se consumen desde el frontend.

## Backend (`backend_business`)

Archivo principal: apps/backend/app/backend_business/api.py

### 1. Analytics por ciudad de compra

- **Ruta**: `GET /api/v1/dashboard/entry-city`
- **Descripción**: agrega los eventos distribuidos que tienen `entryCity` en `payload_json` y devuelve cuántas operaciones se originaron desde cada ciudad.
- **Implementación**:
  - Lee directamente de la tabla `distributed_events` (PostgreSQL, nodo 1/2).
  - Usa una consulta SQL con JSONB: agrupa por `payload_json->>'entryCity'`.
- **Respuesta (data)**: lista de objetos `EntryCityAnalyticsItem`:
  - `entryCity`: nombre de la ciudad de compra.
  - `totalOperations`: cantidad de operaciones registradas desde esa ciudad.
- **Uso en frontend**:
  - Hook: `useEntryCityAnalytics(initialLimit = 5)` en apps/frontend/src/dashboard/api_state/dashboardState.js.
  - Sección: bloque "Top ciudades (entryCity)" dentro de `TechnicalSection` en apps/frontend/src/dashboard/ui/DashboardPage.jsx.

### 2. Resumen de flota

- **Ruta**: `GET /api/v1/dashboard/fleet`
- **Descripción**: vista consolidada de flota a partir de `aircraft`, `aircraft_models` y `flights`.
- **Implementación**:
  - Hace un `SELECT` con joins entre `aircraft`, `aircraft_models` y `flights`.
  - Agrupa por avión y cuenta cuántos vuelos tiene asociados.
- **Respuesta (data)**: lista de `FleetAircraftInfo`:
  - `aircraftId`, `registration`, `fleetId`.
  - `modelCode`, `modelName`.
  - `economySeatCount`, `firstClassSeatCount`.
  - `activeFlights`: número de vuelos asociados a ese avión.
- **Uso en frontend**:
  - Cliente: función `fetchFleetOverview` en apps/frontend/src/dashboard/api_state/dashboardApi.js.
  - Aún **no** se pinta en la UI; queda listo para que se añada un bloque de "Flota" en el dashboard cuando sea necesario.

### 3. Métricas básicas de sincronización

- **Ruta**: `GET /api/v1/dashboard/sync-metrics`
- **Descripción**: expone un resumen simple de la tabla `distributed_events` del nodo actual.
- **Implementación**:
  - Cuenta total de eventos y eventos con `conflict_flag = true`.
  - Toma el máximo de `physical_timestamp_ms` como último evento conocido.
- **Respuesta (data)**: objeto `SyncMetricsInfo`:
  - `totalEvents`: total de eventos distribuidos locales.
  - `conflictEvents`: número de eventos marcados con conflicto.
  - `lastEventPhysicalTimestampMs`: timestamp físico del último evento.
- **Uso en frontend**:
  - Hook: `useSyncMetrics()` en apps/frontend/src/dashboard/api_state/dashboardState.js.
  - Sección: parte "Sync local" dentro de `TechnicalSection` en apps/frontend/src/dashboard/ui/DashboardPage.jsx, donde se muestran `Eventos` y `Conflictos` junto a la salud de bases de datos.

## Frontend (`apps/frontend`)

### Capa de API del dashboard

Archivo: apps/frontend/src/dashboard/api_state/dashboardApi.js

Se añadieron tres funciones que usan el cliente Axios con `baseURL: "/api/v1"`:

- `fetchEntryCityAnalytics(client, { limit })` → `GET /dashboard/entry-city`.
- `fetchFleetOverview(client)` → `GET /dashboard/fleet`.
- `fetchSyncMetrics(client)` → `GET /dashboard/sync-metrics`.

### Hooks de estado

Archivo: apps/frontend/src/dashboard/api_state/dashboardState.js

- `useEntryCityAnalytics(initialLimit = 5)`
  - Llama a `fetchEntryCityAnalytics`.
  - Devuelve `{ loading, error, items }`, donde `items` es la lista de ciudades.
- `useSyncMetrics()`
  - Llama a `fetchSyncMetrics`.
  - Devuelve `{ loading, error, metrics }`, con el objeto `SyncMetricsInfo`.

### Integración en el dashboard

Archivo: apps/frontend/src/dashboard/ui/DashboardPage.jsx

En el componente `TechnicalSection`:

- Se importan y usan los hooks `useEntryCityAnalytics` y `useSyncMetrics` además de `useTechnicalHealth`.
- El bloque de "Salud Técnica" ahora muestra:
  - Bases de datos (PG/MDB) y configuración (Timeout y Refund) usando `/health`.
  - Métricas de sync locales: total de eventos y conflictos (`/api/v1/dashboard/sync-metrics`).
  - Top de ciudades de compra (`entryCity`) agregadas (`/api/v1/dashboard/entry-city`).

Con esto, el dashboard sigue consumiendo solo `NODE_1`/`NODE_2`, pero ya refleja partes clave del modelo distribuido (eventos, conflictos, origen de compra) con endpoints reales del backend.
