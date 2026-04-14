# Dashboard de empresa – Resumen de implementación

Este documento resume **qué se implementó ya en el dashboard**, **qué pide el docente** según las diapositivas y **qué faltaría** para llegar al 100 % de lo solicitado.

## 1. Contexto general

- El backend distribuido ya está validado end‑to‑end (según `instrucciones.md`): health, búsqueda, seat‑map, reserva, compra, refund, etc.
- Para el dashboard se acordó **no inventar métricas** que el backend no expone todavía.
- El frontend se monta sobre `NODE_1` o `NODE_2` vía proxy de Vite (`/api` → `http://127.0.0.1:8001`).

Rutas clave de backend usadas por el dashboard:

- `GET /api/v1/dashboard/summary`
- `GET /api/v1/dashboard/flights?limit=50&onlyWithSeats=true`
- `GET /api/v1/flights/{flightId}`
- `GET /api/v1/flights/{flightId}/seats`
- `GET /api/v1/flights/{flightId}/passengers`
- `GET /health` (para la sección técnica distribuida)

## 2. Lo que ya está implementado en el dashboard

Código principal:

- Estado/API:
  - `apps/frontend/src/dashboard/api_state/dashboardApi.js`
  - `apps/frontend/src/dashboard/api_state/dashboardState.js`
- UI:
  - `apps/frontend/src/dashboard/ui/DashboardPage.jsx`
  - Integración en router: `apps/frontend/src/router.jsx` (`/dashboard`)

### 2.1 Resumen operativo (KPIs)

Se consumen los campos de `DashboardSummaryInfo` y se muestran como tarjetas:

- Vuelos totales (`totalFlights`)
- Vuelos con asientos / sin asientos (`flightsWithSeats`, `flightsWithoutSeats`)
- Total de asientos (`totalSeats`)
- Seats por estado: `AVAILABLE`, `RESERVED`, `SOLD`, `REFUND_PENDING`, `REFUNDED_AVAILABLE`
- Tickets totales y por estado: `PAID`, `REFUND_PENDING`, `REFUNDED`

Esto cubre parcialmente los **“Totalizadores de Asientos”** de la diapositiva (Libre / Reservado / Vendido), añadiendo además los estados de refund que usa el sistema distribuido.

### 2.2 Tabla de vuelos (panel operativo)

Se construye una tabla con los datos de `FlightDashboardInfo`:

- Código de vuelo
- Origen / destino
- Hora de salida programada (UTC ms formateado a hora local del navegador)
- Estado del vuelo (`status`)
- Resumen de cabina económica: disponibles / reservados / vendidos
- Resumen de primera clase: disponibles / reservados / vendidos

Esta tabla permite seleccionar un vuelo para alimentar el panel de detalle.

### 2.3 Panel de detalle por vuelo

Al seleccionar un vuelo en la tabla se ejecutan en paralelo:

- `GET /api/v1/flights/{flightId}` → detalle del vuelo
- `GET /api/v1/flights/{flightId}/seats` → lista plana de seats (número, clase, estado)
- `GET /api/v1/flights/{flightId}/passengers` → lista de pasajeros

El panel muestra:

- Resumen del vuelo (ruta, salida, estado, contadores de seats por cabina).
- **Mini mapa de asientos** (primeros ~40 seats) coloreado por `seatState`.
- **Lista de pasajeros del vuelo** (pasaporte, nombre, email).

Esto cumple la parte de **“Listas de Pasajeros”** y muestra también un estado visual del inventario de seats por vuelo.

### 2.4 Sección técnica distribuida

Usando `GET /health` y la configuración oficial (`config/app_settings.py`), se muestra un bloque informativo:

- `postgres=true/false` y `mongo=true/false` del nodo usado por el dashboard.
- Recordatorio de:
  - `DISTRIBUTED_TIMEOUT_SECONDS` (timeout distribuido oficial, 10 s).
  - `REFUND_PROPAGATION_DELAY_MINUTES` (delay eventual de refund, 15 min).
  - Recomendación: dashboard debe consumir `NODE_1` o `NODE_2`, **no** `NODE_3`.
- Nota aclaratoria: las métricas finas de concurrencia se gestionan en `sync_logic` / `sync_runtime` y se mostrarán cuando existan endpoints dedicados.

Con esto se cubre parcialmente el punto de **“Sincronización y Consistencia (métricas técnicas)”**, pero de forma honesta (config + health, sin inventar números).

## 3. Comparación con lo que pide el docente

Según las diapositivas del “Dashboard de empresa”, los requisitos principales son:

### 3.1 Indicadores de Ventas y Rentabilidad (Punto 1)

> Resumen de Ventas por Clase (Primera / Turista), montos en Bs.
> Tarifa aplicada según rutas y tipos de avión.

- **Estado actual**: el backend no expone aún endpoints que entreguen **montos agregados de ingresos** por clase/ticket ni por tarifa.
- **Dashboard actual**: sólo muestra **conteos** de tickets por estado, no dinero.
- **Conclusión**: esta sección **NO está implementada** todavía; requiere trabajo adicional de backend (y luego UI).

### 3.2 Estados de Inventario y Operaciones (Punto 2)

> Totalizadores de Asientos Libre / Reservado / Vendido.
> Estado de Vuelos según su estado (SCHEDULED, DELAYED, CANCELLED, IN_FLIGHT, LANDED…).

- **Totalizadores de asientos**: ✔️ **CUBIERTO** (y extendido con estados de refund) mediante `DashboardSummaryInfo`.
- **Estado de vuelos por estado**: ⚠️ **PARCIAL**.
  - Se muestra la **lista de vuelos con su `status` individual**, pero no hay aún **contadores agregados** de cuántos vuelos hay en cada estado.

### 3.3 Sincronización y Consistencia (Punto 3)

> Delay de sincronización real, conflictos de concurrencia, estado global consistente.

- **Estado actual backend**: existen Lamport, vector clocks, runtime de sync y se validó e2e, pero **no hay un endpoint público** que ya devuelva “conflictos resueltos”, “delay promedio”, etc.
- **Dashboard actual**: muestra health + configuración oficial (`DISTRIBUTED_TIMEOUT_SECONDS`, `REFUND_PROPAGATION_DELAY_MINUTES`) y texto explicativo.
- **Conclusión**: **no se muestran métricas numéricas vivas** de delay/conflictos; la sección es informativa, alineada con la guía de backend para no inventar datos.

### 3.4 Datos Geográficos y de Búsqueda (Punto 4)

> Ubicación de compra (entryCity) y rutas más solicitadas.

- **Estado actual backend**: `entryCity` y `entryNodeId` se guardan como metadata en reservas/compras, pero no existe un endpoint de analytics consolidado.
- **Dashboard actual**: no muestra aún ciudades de compra ni ranking de rutas solicitadas.
- **Conclusión**: **pendiente**; requiere endpoints nuevos o consulta a eventos para construir estadísticas.

### 3.5 Gestión de Flota y Pasajeros (Punto 5)

> Disponibilidad de flota (50 aviones por modelo) y listas de pasajeros.

- **Listas de pasajeros**: ✔️ **CUBIERTO** a nivel de vuelo (`/flights/{id}/passengers`).
- **Disponibilidad de flota (50 aviones, modelos)**: ❌ **NO CUBIERTO**.
  - El modelo de datos sí tiene flota, pero en la auditoría no se documentó un endpoint público de flota.
  - El dashboard actual no incluye una vista de 50 aviones.

## 4. Qué falta para cumplir totalmente con el docente

Dividido en **trabajo de backend** (necesario) y **trabajo de frontend (dashboard)**.

### 4.1 Backend necesario

1. **Ventas y rentabilidad**
	- Endpoint tipo: `GET /api/v1/dashboard/sales-summary` que devuelva:
	  - `totalRevenueEconomy`, `totalRevenueFirstClass`.
	  - Tal vez ingresos por ruta/tarifa si se quiere llegar a “tarifas aplicadas”.

2. **Conteo de vuelos por estado**
	- Ampliar `DashboardSummaryInfo` o crear endpoint dedicado con:
	  - `flightsByStatus: { SCHEDULED: n, DELAYED: m, CANCELLED: … }`.

3. **Métricas distribuidas vivas (opcional/avanzado)**
	- Endpoints internos o públicos que devuelvan:
	  - Número de conflictos detectados/resueltos.
	  - Delay medio entre nodos, último timestamp de sync, etc.

4. **Analytics geográficos y rutas**
	- Endpoint de analytics que agregue por `entryCity` y/o por `(origin, destination)` con contadores de compras.

5. **Flota**
	- Endpoint con la lista de los “50 aviones” y su estado operativo, por modelo.

### 4.2 Trabajo de frontend (sobre esos endpoints)

1. **Sección de ventas y rentabilidad**
	- Nuevas tarjetas KPI para ingresos por clase.
	- Gráfico sencillo (barras o donut) para comparar Primera Clase vs Turista.

2. **Estado de vuelos por estado**
	- Componente que muestre contadores por `status` (barra apilada, donut o chips con números).

3. **Métricas distribuidas avanzadas**
	- Reemplazar/acompañar el bloque textual técnico actual con números reales cuando el backend los exponga.

4. **Datos geográficos**
	- Tabla o gráfico simple con “Top ciudades de compra” y/o “Rutas más solicitadas”.

5. **Flota**
	- Vista de tabla para los 50 aviones: modelo, estado operativo, capacidad.

## 5. Resumen corto

- **Hecho**: dashboard funcional sobre datos reales del backend (KPIs de seats/tickets, tabla de vuelos, detalle con mapa de asientos y pasajeros, sección técnica básica de salud/sync).
- **Pendiente de backend**: endpoints de ventas (monto Bs), analytics de `entryCity` y rutas, agregados por estado de vuelo, métricas de sync vivas, endpoint de flota.
- **Pendiente de frontend**: vistas/gráficos adicionales que consuman esos endpoints cuando existan.

Mientras esos endpoints no estén disponibles, el dashboard actual muestra **todo lo que el backend realmente ofrece** sin inventar cifras, y deja clara la separación entre datos operativos implementados y métricas avanzadas aún no expuestas.

