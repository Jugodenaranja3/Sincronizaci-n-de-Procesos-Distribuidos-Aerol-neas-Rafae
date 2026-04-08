# ✈️ Especificación Oficial: Sistema Distribuido Aerolíneas Rafael Pabón

Este documento constituye la **fuente de verdad única** para el desarrollo del sistema. [cite_start]No se permiten improvisaciones en nombres de campos, entidades, algoritmos o reglas de sincronización[cite: 1, 691, 1338, 2158].

---

## 1. 🎯 Prioridad Máxima e Integridad
* [cite_start]**Regla de Oro:** Un asiento de un vuelo **nunca** puede quedar asignado simultáneamente a más de una persona[cite: 25, 711, 1004, 1343].
* [cite_start]**Consistencia sobre Disponibilidad:** Si existe duda, conflicto o timeout, el sistema **rechaza** la operación antes de arriesgar una doble asignación[cite: 1357, 1358, 1661].
* [cite_start]**Capacidad del Sistema:** Debe soportar consulta de vuelos, cálculo de rutas óptimas, gestión de asientos, reservas, compras, devoluciones, dashboard gerencial y generación de boletos PDF [cite: 13-22, 991-998].

---

## 2. 🛠️ Stack Tecnológico Oficial
* [cite_start]**Backend:** Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy, ReportLab (PDF) [cite: 2978-2985].
* [cite_start]**Frontend:** React 18, Vite, JavaScript, Axios, CSS [cite: 2987-2991].
* **Bases de Datos (Distribución Obligatoria):**
    * [cite_start]**NODE_1:** PostgreSQL 16[cite: 3001, 3006].
    * **NODE_2:** PostgreSQL 16[cite: 3001, 3007].
    * **NODE_3:** MongoDB 7[cite: 3002, 3008].

---

## 3. 🌐 Reglas de Sincronización y Concurrencia
[cite_start]El sistema opera con **3 nodos** (NODE_1, NODE_2, NODE_3) [cite: 1361-1364].

### 🕒 Gestión del Tiempo
* **Tiempo Físico:** Únicamente para auditoría, logs y visualización. Se almacena en **UTC epoch milisegundos** (bigint) [cite: 580, 638-643, 1411-1413].
* **Tiempo Lógico (Orden Distribuido):**
    * **Relojes de Lamport:** Para orden total y desempate[cite: 1427, 1447].
    * [cite_start]**Relojes Vectoriales:** Vector de 3 posiciones para detectar causalidad ($A \to B$) y concurrencia ($A || B$) [cite: 1453-1458, 1480-1482].

### ⚔️ Resolución de Conflictos (Orden de Desempate)
[cite_start]Si dos eventos son concurrentes, el ganador se decide estrictamente por [cite: 1507-1511, 1642-1644]:
1. Menor `lamportTime`.
2. Menor `originNodeId` (NODE_1 < NODE_2 < NODE_3).
3. Menor `eventId` (lexicográfico).

### 🚦 Modos de Consistencia
1. **Fuerte (Operaciones Críticas):** `RESERVE_SEAT`, `BUY_SEAT`, `CANCEL_RESERVATION`. [cite_start]Timeout de **10 segundos**; si no hay respuesta de los 3 nodos, se aborta la transacción[cite: 1401, 1548, 1655].
2. **Eventual:** Solo para `CONFIRM_TICKET_REFUND` (liberación final del asiento). [cite_start]Retraso configurable de hasta **15 minutos**[cite: 1406, 1407, 1631].

---

## 4. 🗄️ Modelo de Datos (Entidades Core)
[cite_start]*Usar PascalCase para Entidades y camelCase para campos*[cite: 584, 591].

| Entidad | Campos Clave Obligatorios |
| :--- | :--- |
| [cite_start]**Airport** | id, code, cityName, countryCode, utcOffset, isActive [cite: 47-53] |
| [cite_start]**RouteEdge** | id, originAirportCode, destinationAirportCode, economyBaseCost, firstClassBaseCost [cite: 65-72] |
| [cite_start]**Flight** | id, flightCode, scheduledDepartureDateTime, originAirportCode, destinationAirportCode, status [cite: 130-148] |
| [cite_start]**Seat** | id, flightId, seatNumber, seatClass, seatState, currentPassengerId, version [cite: 187-198] |
| [cite_start]**Reservation** | id, flightId, seatId, passengerId, reservationStatus, expiresAt, lamportTime, vectorClockSnapshot [cite: 253-264] |
| [cite_start]**Ticket** | id, ticketNumber, passengerId, ticketStatus, pricePaid, pdfPath, lamportTime [cite: 291-307] |
| [cite_start]**DistributedEvent** | id, eventType, entityId, originNodeId, lamportTime, vectorClock, payloadJson [cite: 362-378] |

---

## 5. 🔌 Contratos API y Comunicación
* **Respuesta Estándar:** Todas las respuestas deben incluir `success`, `message`, `data`, `meta` (con clocks) y `errors`[cite: 1787, 1788].
* **Endpoints Públicos Clave:**
    * `GET /api/v1/flights/search` [cite: 1821]
    * [cite_start]`POST /api/v1/reservations` [cite: 1826]
    * [cite_start]`POST /api/v1/tickets/purchase` [cite: 1827]
    * `GET /api/v1/routes/optimal` [cite: 1831]
* **Endpoints Internos (Replicación):**
    * `POST /internal/v1/events/replicate` [cite: 1973]
    * [cite_start]`POST /internal/v1/events/ack` / `reject` [cite: 1974, 1975]

---

## 6. 🛤️ Algoritmos de Rutas
1. [cite_start]**Dijkstra:** Para encontrar el camino más corto entre aeropuertos[cite: 1005, 1185, 3180].
2. [cite_start]**TSP (o aproximación):** Para rutas compuestas[cite: 1186, 3181].
3. [cite_start]**Criterios:** * **Principal:** Menor Costo (`LOWEST_COST`)[cite: 497, 1016, 1188].
    * [cite_start]**Secundario:** Menor Tiempo (`LOWEST_TIME`)[cite: 497, 1017, 1189].

---

## 7. 👥 Reparto de Tareas (Fase 1)
* **Persona 1 (Datos & Integración):** Docker Compose, conexiones SQL/NoSQL, scripts de carga de CSV, normalización de vuelos y archivos compartidos (`main.py`, `settings.py`) [cite: 2512-2534, 3060-3131].
* [cite_start]**Persona 2 (Negocio & Rutas):** Servicios de reserva/compra, algoritmos Dijkstra/TSP, generación de PDF y endpoints públicos [cite: 2552-2578, 3146-3216].
* [cite_start]**Persona 3 (Sync Logic):** Implementación de Lamport, Vector Clocks, comparación causal y lógica de resolución de conflictos [cite: 2596-2612, 3230-3278].
* **Persona 4 (Sync Runtime):** Replicación inter-nodos (HTTP), manejo de ACK/REJECT, timeout distribuido y consistencia eventual del refund [cite: 2627-2645, 3291-3351].

---

## 8. 📂 Estructura del Repositorio
```text
/
├── apps/
│   ├── backend/app/
│   │   ├── backend_data/      (P1)
│   │   ├── backend_business/  (P2)
│   │   ├── sync_logic/        (P3)
│   │   └── sync_runtime/       (P4)
│   └── frontend/              (Fase 2)
├── config/app_settings.py     (Única fuente de configurables)
├── data/input/                (CSV oficiales)
├── db/                        (Config de Postgres/Mongo)
└── docs/                      (Documentación técnica externa)




Documento 7 — Prompt técnico

Ejecución operativa exacta por persona, documentación externa del proyecto, stack tecnológico, guía de ejecución tentativa y checklist de cumplimiento de entregables y criterios de evaluación

PROMPT

Quiero que tomes el siguiente texto como la guía operativa oficial, obligatoria y vigente para:

la ejecución exacta del trabajo por persona,

la documentación externa del proyecto,

el stack tecnológico oficial,

la validación funcional del sistema,

y la verificación de cumplimiento de entregables y criterios de evaluación

del sistema distribuido de reservas aéreas para Aerolíneas Rafael Pabón.

Este documento no redefine la arquitectura, el modelo de datos, las reglas de sincronización ni los contratos API ya definidos en los Documentos 1, 2, 3, 4 y 5.
Este documento define cómo debe ejecutarse el trabajo y cómo debe verificarse que el proyecto realmente cumple la práctica.

No cambies:

la lógica del sistema,

las entidades oficiales,

los contratos API,

las reglas de sincronización,

ni la prioridad principal del proyecto: evitar la doble asignación de asientos.

No incluyas guiones de presentación, tiempos por integrante, ni bloques de exposición.
Sí debes dejar:

las tareas exactas por persona,

la documentación externa mínima obligatoria,

la guía tentativa de ejecución del sistema,

y la verificación de cumplimiento de entregables y criterios de evaluación.

El objetivo de este documento es que el equipo pueda:

construir el sistema por fases sin confusión,

documentarlo fuera del código de una manera útil,

ejecutarlo y validarlo cuando ya esté implementado,

y comprobar si realmente cumple lo que la práctica exige.



1. Aclaración oficial sobre la documentación del proyecto

La documentación operativa y explicativa del proyecto será externa al código.

Esto significa que la documentación podrá elaborarse en:

Word (.docx)

o

texto plano (.txt)

según convenga al equipo.

Regla obligatoria

Cada persona debe mantener actualizada su documentación externa de módulo.
Esa documentación debe servir para:

entender qué hizo,

entender qué archivos tocó,

entender qué dependencias usa,

entender qué configurables afectan su módulo,

entender cómo se prueba,

y usarla como contexto para consultar a una IA si aparece un problema.

Formato obligatorio de la documentación externa por persona

Cada persona debe tener un documento externo propio, con nombre claro, por ejemplo:

DOC-P1-backend-data.docx o .txt
DOC-P2-backend-business.docx o .txt
DOC-P3-sync-logic.docx o .txt
DOC-P4-sync-runtime.docx o .txt

En la fase 2, esos mismos documentos se actualizan con la parte de frontend correspondiente.

Contenido obligatorio de cada documento externo

Cada documento externo debe contener exactamente:

Nombre del módulo
Responsable
Carpetas y archivos principales
Qué problema resuelve
Entradas
Salidas
Dependencias
Configurables usados
Endpoints o entidades que toca
Cómo se ejecuta
Cómo se prueba
Errores comunes
Pendientes actuales

Regla obligatoria

La documentación externa debe reflejar el estado real del módulo.
No se permite documentación vacía, decorativa o desactualizada.



2. Objetivo operativo general del proyecto

El equipo debe construir un sistema distribuido que cumpla la práctica con:

3 nodos distribuidos,

consulta de vuelos,

rutas óptimas con Dijkstra y TSP o aproximación razonable,

reserva de asientos,

compra de boletos,

cancelación y devolución,

dashboard funcional,

sincronización distribuida con relojes de Lamport y relojes vectoriales,

replicación entre nodos,

prevención de doble asignación de asientos,

generación de boletos PDF,

y, si el tiempo lo permite después de cerrar lo principal, extensión compatible tipo Wallet.

La prioridad máxima del proyecto sigue siendo:

un asiento no puede quedar asignado a más de una persona al mismo tiempo.



3. Stack tecnológico oficial

Este será el stack oficial del proyecto.

Backend

Python 3.12
FastAPI
Uvicorn
Pydantic
SQLAlchemy
psycopg
pymongo
ReportLab para PDF

Frontend base oficial

React 18
Vite
JavaScript
Axios
CSS

Estructura de frontend actualmente aceptada

El frontend seguirá usando React + Vite como base oficial.

Además, el equipo podrá organizar el frontend por módulo o por pantalla, de manera que cada bloque tenga su propia carpeta de componentes y estilos.
Esta organización por carpeta propia de UI y estilos queda aceptada como estructura tentativa de trabajo, siempre que:

no cambie el stack base,

no rompa los contratos API,

no duplique componentes,

y no mezcle dashboard con flujo de venta.

Bases de datos

PostgreSQL 16
MongoDB 7

Infraestructura local

Docker Compose

Regla oficial sobre nodos

NODE_1 usará PostgreSQL
NODE_2 usará PostgreSQL
NODE_3 usará MongoDB

Regla oficial sobre tiempo

Todos los timestamps del sistema deben mantenerse en UTC epoch milisegundos.

El tiempo físico sirve para auditoría, logs, PDF, dashboard y timeouts.
El orden lógico distribuido sigue dependiendo de Lamport y vector clocks.



4. Parámetros configurables obligatorios

Hay valores que la práctica marca explícitamente como configurables o modificables durante la ejecución.
Estos deben quedar centralizados en un solo archivo fácil de encontrar.

Ubicación obligatoria única

/config/app_settings.py

Además, deben quedar explicados en:

/docs/configurables.md

Configurables obligatorios mínimos

REFUND_PROPAGATION_DELAY_MINUTES = 15
INITIAL_SOLD_PERCENTAGE = 73
INITIAL_RESERVED_PERCENTAGE = 3

Configurables operativos que también deben centralizarse

DISTRIBUTED_TIMEOUT_SECONDS = 10
ROUTE_PRIMARY_CRITERION = "LOWEST_COST"
ROUTE_SECONDARY_CRITERION = "LOWEST_TIME"

Regla obligatoria

La persona que implemente el uso real de un configurable debe leerlo desde el archivo central.
No se permite hardcodear estos valores dentro de servicios, rutas, pruebas o frontend.

Resultado esperado

Si el docente pide cambiar:

15 minutos,
73%,
3%,
timeout,
o criterio de rutas,

el equipo debe poder abrir un solo archivo, cambiar el valor y volver a ejecutar sin buscarlo en varios lugares.



5. Estructura operativa vigente del proyecto

La ejecución del trabajo debe respetar la estructura definida en el Documento 6 vigente:

/apps/backend/app/backend_data/
/apps/backend/app/backend_business/
/apps/backend/app/sync_logic/
/apps/backend/app/sync_runtime/
/apps/frontend/src/dashboard/
/apps/frontend/src/sales_ux/
/apps/frontend/src/shared/
/config/
/data/
/db/
/scripts/
/docs/

Regla operativa

Las personas trabajan únicamente en su zona asignada.
Los archivos compartidos solo los consolida la Persona 1.
La documentación externa por persona complementa, pero no reemplaza, la estructura del proyecto.



6. Fase 1 — Ejecución exacta por persona

La fase 1 cubre backend, datos, sincronización, replicación y cumplimiento técnico principal de la práctica.

El frontend real no empieza hasta que la fase 1 esté estable.



6.1 Persona 1 — Backend datos + configuración + integración base

Misión exacta

Tu trabajo es dejar listo el núcleo técnico que sostiene todo el proyecto:

configuración central,
persistencia,
dataset,
matrices,
scripts de carga,
normalización,
estructura base ejecutable,
y archivos compartidos de integración.

Carpetas y archivos bajo tu responsabilidad

/apps/backend/app/backend_data/
/config/
/data/
/db/
/scripts/data_load/
/scripts/run/
/scripts/checks/
/docker-compose.yml
/.env.example
/README.md
/docs/configurables.md
/docs/runbook.md
/docs/data-model/entity-map.md
/docs/integration-map.md
/apps/backend/app/main.py
/apps/backend/app/settings.py
/apps/frontend/src/main.jsx
/apps/frontend/src/router.jsx
/apps/frontend/src/shared/

Tareas exactas

Paso 1 — Crear y consolidar configuración central
Debes crear y mantener:

/config/app_settings.py
/config/env/*
/config/configurables.example.env
/.env.example

Debes dejar funcionando ahí todos los configurables oficiales.

Paso 2 — Preparar infraestructura local
Debes dejar lista la ejecución local con Docker Compose para:

PostgreSQL
MongoDB

Debes preparar la base para correr 3 nodos backend y 1 frontend en la misma laptop.

Paso 3 — Implementar persistencia base
Debes implementar en backend_data:

conexión PostgreSQL
conexión MongoDB
sesiones o clientes
repositorios base
modelos persistentes alineados al Documento 3

Paso 4 — Preparar carga de datos
Debes crear scripts de carga para:

flights.csv
cost_matrix_economy.csv
cost_matrix_first_class.csv
time_matrix.csv

Paso 5 — Implementar normalización obligatoria
Debes hacer que todos los vuelos futuros queden en SCHEDULED antes de operar.

Paso 6 — Implementar validación de coherencia operativa
Debes verificar que una aeronave no aparezca iniciando rutas desde aeropuertos imposibles.

Paso 7 — Dejar base integrable para negocio y sync
Debes dejar backend_data listo para ser consumido por backend_business y sync_runtime sin duplicar persistencia.

Paso 8 — Consolidar archivos compartidos
Debes mantener como única persona autorizada para cambios en:

main.py
settings.py
main.jsx
router.jsx
shared/

Paso 9 — Actualizar documentación externa e interna
Debes actualizar tu documento externo y los documentos mínimos del proyecto.

No puedes

implementar la lógica funcional completa de negocio,
implementar Lamport o vector clocks,
implementar endpoints públicos completos,
implementar endpoints internos de sincronización.

Tu trabajo se considera terminado solo si

las bases levantan,
las conexiones funcionan,
el dataset carga,
las matrices cargan,
los vuelos futuros se normalizan,
la validación de aeronaves existe,
los configurables están centralizados,
y backend_data queda listo para consumo por otros módulos.



6.2 Persona 2 — Backend negocio + rutas + PDF + APIs públicas

Misión exacta

Tu trabajo es construir el backend funcional visible del sistema:

reglas de negocio,
búsqueda,
reserva,
compra,
cancelación,
refund,
rutas óptimas,
dashboard backend,
PDF,
y endpoints públicos.

Carpetas y archivos bajo tu responsabilidad

/apps/backend/app/backend_business/
/docs/api-index.md

Tareas exactas

Paso 1 — Implementar servicios de negocio
Debes implementar servicios para:

buscar vuelos
obtener detalle de vuelo
obtener mapa de asientos
buscar pasajero por pasaporte
crear pasajero
reservar asiento
comprar asiento
cancelar reserva
solicitar refund
confirmar refund
listar pasajeros por vuelo
calcular dashboard summary
calcular dashboard flights

Paso 2 — Implementar rutas óptimas
Debes implementar:

Dijkstra
TSP o aproximación razonable

Debes respetar el criterio oficial:

principal LOWEST_COST
secundario LOWEST_TIME

Debes permitir consultar ambas variantes cuando corresponda.

Paso 3 — Implementar reglas funcionales sensibles
Debes respetar:

no reservar asiento no disponible
no comprar asiento vendido
no comprar asiento reservado por otra persona
no reutilizar asiento en REFUND_PENDING
generar ticket solo cuando la compra sea válida

Paso 4 — Implementar contratos públicos
Debes implementar exactamente los endpoints públicos del Documento 5.

Paso 5 — Implementar respuesta estándar
Debes respetar success, message, data, meta y errors en todas las respuestas JSON.

Paso 6 — Implementar PDF
Debes generar boleto PDF únicamente para tickets PAID.

Paso 7 — Preparar extensión Wallet sin desplazar lo principal
Después de cerrar lo obligatorio de algoritmos, UX funcional backend, dashboard, sincronización y PDF, debes dejar el flujo preparado para una posible extensión tipo Wallet.
Eso no puede desplazar ni retrasar la implementación principal del sistema.

Paso 8 — Crear pruebas de negocio
Debes probar:

búsqueda
detalle
mapa de asientos
reserva
compra
cancelación
refund request
refund confirm
rutas
dashboard
PDF

Paso 9 — Actualizar documentación externa e interna
Debes actualizar tu documento externo y /docs/api-index.md.

No puedes

reimplementar persistencia base,
implementar Lamport,
implementar vector clocks,
implementar replicación entre nodos,
implementar endpoints internos.

Tu trabajo se considera terminado solo si

los endpoints públicos responden,
las reglas de negocio se cumplen,
rutas funcionan,
dashboard backend funciona,
PDF funciona,
y el backend visible del sistema queda completo y estable.



6.3 Persona 3 — Sync logic

Misión exacta

Tu trabajo es construir la lógica distribuida pura del sistema:

Lamport,
vector clocks,
comparación causal,
concurrencia,
desempate,
y resolución lógica de conflictos.

Carpetas y archivos bajo tu responsabilidad

/apps/backend/app/sync_logic/
/docs/sync/rules-summary.md

Tareas exactas

Paso 1 — Implementar reloj Lamport
Debes implementar:

estado inicial,
incremento en evento local,
actualización al recibir evento remoto.

Paso 2 — Implementar vector clocks
Debes implementar:

vector fijo de 3 posiciones,
incremento local,
merge al recibir evento,
serialización y deserialización.

Paso 3 — Implementar estructura del evento distribuido
Debes dejar definido el DistributedEvent alineado al Documento 3 y al Documento 5.

Paso 4 — Implementar comparación de eventos
Debes implementar:

causalidad,
concurrencia,
desempate por lamportTime,
desempate por originNodeId,
desempate por eventId.

Paso 5 — Implementar resolución lógica de conflictos
Debes definir el ganador y el perdedor de eventos incompatibles sobre el mismo asiento.

Paso 6 — Implementar rechazo de doble asignación
Debes garantizar a nivel lógico que nunca puedan consolidarse dos asignaciones incompatibles sobre el mismo asiento.

Paso 7 — Crear pruebas lógicas
Debes probar:

Lamport local
Lamport remoto
vector local
vector remoto
causalidad
concurrencia
desempate
conflicto de dos eventos sobre el mismo asiento

Paso 8 — Actualizar documentación externa e interna
Debes actualizar tu documento externo y /docs/sync/rules-summary.md.

No puedes

implementar rutas internas HTTP,
implementar logs de replicación reales,
implementar timeout operativo,
redefinir reglas de negocio completas,
modificar frontend.

Tu trabajo se considera terminado solo si

Lamport funciona,
vector clocks funcionan,
los eventos se comparan correctamente,
el conflicto se resuelve correctamente,
y sync_logic queda listo para que sync_runtime lo use sin reescribir reglas.



6.4 Persona 4 — Sync runtime + replicación + concurrencia aplicada

Misión exacta

Tu trabajo es ejecutar operativamente el protocolo distribuido:

replicación,
ACK,
REJECT,
timeout,
aplicación remota,
logs distribuidos,
y consistencia eventual del refund.

Carpetas y archivos bajo tu responsabilidad

/apps/backend/app/sync_runtime/

Tareas exactas

Paso 1 — Consumir la lógica de sync_logic
Debes usar Lamport, vector clocks, comparación y resolución ya definidos por Persona 3.

Paso 2 — Implementar endpoints internos
Debes implementar exactamente:

/internal/v1/events/replicate
/internal/v1/events/ack
/internal/v1/events/reject
/internal/v1/seats/{seatId}/state
/internal/v1/state/rebuild

Paso 3 — Implementar protocolo distribuido de operación crítica
Debes implementar para reserva, compra y cancelación:

creación de evento
envío a otros nodos
recepción de ACK o REJECT
confirmación si recibe validación completa
reversión si falla
rechazo por timeout

Paso 4 — Implementar timeout distribuido
Debes rechazar la operación si no se valida en el tiempo configurado.

Paso 5 — Implementar logs distribuidos
Debes registrar claramente:

requestId
eventId
originNodeId
targetNodeId
lamportTime
vectorClock
decisión
resultado final

Paso 6 — Implementar refund en dos etapas
Debes separar:

REQUEST_TICKET_REFUND
CONFIRM_TICKET_REFUND

La primera debe replicarse rápidamente.
La segunda debe usar consistencia eventual con el delay configurable.

Paso 7 — Bloquear asiento en REFUND_PENDING
Mientras el asiento esté en ese estado, no puede reservarse ni comprarse.

Paso 8 — Crear pruebas distribuidas
Debes probar:

replicate
ack
reject
timeout
conflicto real entre nodos
convergencia de estado
refund eventual

Paso 9 — Actualizar documentación externa
Debes actualizar tu documento externo con flujo, errores comunes y prueba del módulo.

No puedes

reimplementar Lamport o vector clocks,
redefinir el criterio de conflicto,
modificar reglas de negocio completas,
implementar frontend.

Tu trabajo se considera terminado solo si

replicación funciona,
ACK y REJECT funcionan,
timeout funciona,
convergencia funciona,
refund eventual funciona,
y la doble asignación queda bloqueada en ejecución real.



7. Cierre obligatorio de la fase 1

La fase 1 se considera terminada solo si se cumple todo esto:

dataset cargado
matrices cargadas
vuelos futuros en SCHEDULED
validación de aeronaves operativa
persistencia PostgreSQL operativa
persistencia MongoDB operativa
consulta de vuelos operativa
detalle de vuelo operativo
mapa de asientos operativo
pasajero por pasaporte operativo
reserva operativa
compra operativa
cancelación operativa
refund request operativo
refund confirm operativo
PDF operativo
Lamport operativo
vector clocks operativos
replicación operativa
conflicto distribuido operativo
timeout operativo
refund eventual operativo
prevención de doble asignación operativa



8. Fase 2 — Ejecución exacta por persona en frontend

La fase 2 empieza solo cuando la fase 1 ya funciona.

En esta fase:

2 personas trabajan dashboard
2 personas trabajan experiencia de usuario de venta y operación de boletos



8.1 Persona 1 — Dashboard api_state + archivos compartidos frontend

Misión exacta

Tu trabajo es integrar el dashboard con la API real y mantener los archivos compartidos del frontend.

Carpetas y archivos bajo tu responsabilidad

/apps/frontend/src/dashboard/api_state/
/apps/frontend/src/main.jsx
/apps/frontend/src/router.jsx
/apps/frontend/src/shared/

Tareas exactas

Debes implementar:

consumo real del dashboard summary
consumo real del dashboard flights
adaptación de datos para UI
manejo de carga
manejo de error
manejo de refresco
integración de idioma en dashboard
consolidación de router y archivos compartidos

No puedes

diseñar la UI final del dashboard,
hacer fetch de sales_ux dentro de dashboard,
dejar llamadas HTTP duplicadas fuera de api_state.



8.2 Persona 3 — Dashboard UI

Misión exacta

Tu trabajo es construir la parte visual del dashboard.

Carpetas bajo tu responsabilidad

/apps/frontend/src/dashboard/ui/

Tareas exactas

Debes implementar:

pantalla de dashboard global
pantalla de dashboard por vuelo si aplica
componentes visuales de métricas
resumen de:
soldSeats
reservedSeats
availableSeats
refundPendingSeats
income first class
income economy
estado por vuelo

Debes consumir únicamente el estado preparado por Persona 1.

No puedes

hacer fetch directo,
tocar router,
tocar archivos compartidos del frontend.



8.3 Persona 2 — Sales UX api_state

Misión exacta

Tu trabajo es integrar con la API real todo el flujo funcional de venta y operación.

Carpetas bajo tu responsabilidad

/apps/frontend/src/sales_ux/api_state/

Tareas exactas

Debes implementar consumo real de:

search flights
flight detail
seat map
search passenger by passport
create passenger
reserve
purchase
cancel reservation
refund request
refund confirm
download PDF

Debes manejar en estado:

éxito
error
conflicto
timeout

Debes adaptar respuestas para que Persona 4 construya la UI sin tocar contratos.

No puedes

diseñar la UI final,
hacer fetch desde dashboard,
modificar router o shared.



8.4 Persona 4 — Sales UX UI

Misión exacta

Tu trabajo es construir la experiencia visible de búsqueda, selección, asiento y venta.

Carpetas bajo tu responsabilidad

/apps/frontend/src/sales_ux/ui/

Tareas exactas

Debes implementar:

pantalla de búsqueda de vuelos
pantalla de resultados de rutas
pantalla de detalle de vuelo
mapa de asientos
formulario de pasajero
flujo visual de reserva
flujo visual de compra
flujo visual de cancelación
flujo visual de refund request
flujo visual de refund confirm
acción de descarga de PDF

Debes reflejar correctamente:

AVAILABLE
RESERVED
SOLD
REFUND_PENDING
REFUNDED_AVAILABLE

Debes mostrar mensajes claros de:

éxito
rechazo
conflicto
timeout

Debes consumir únicamente el estado preparado por Persona 2.

No puedes

hacer fetch directo,
cambiar contratos,
reimplementar reglas de negocio en frontend.



9. Cierre obligatorio de la fase 2

La fase 2 se considera terminada solo si se cumple todo esto:

frontend levanta
búsqueda de vuelos funciona
resultado de rutas funciona
detalle de vuelo funciona
mapa de asientos funciona
pasajero por pasaporte funciona
alta de pasajero funciona
reserva funciona
compra funciona
cancelación funciona
refund request funciona
refund confirm funciona
PDF descargable funciona
dashboard visual funciona
multiidioma mínimo funciona
conflicto y timeout se representan correctamente en UI



10. Guía tentativa de ejecución del sistema

Esta guía es tentativa porque los comandos exactos dependerán de la implementación final.
No describe comandos definitivos; describe cómo debe ejecutarse funcionalmente el sistema cuando ya esté desarrollado.

Paso 1 — Verificar archivos de entrada
Confirmar que existen:

flights.csv
cost_matrix_economy.csv
cost_matrix_first_class.csv
time_matrix.csv

Paso 2 — Verificar configurables
Abrir /config/app_settings.py y revisar al menos:

REFUND_PROPAGATION_DELAY_MINUTES
INITIAL_SOLD_PERCENTAGE
INITIAL_RESERVED_PERCENTAGE
DISTRIBUTED_TIMEOUT_SECONDS
ROUTE_PRIMARY_CRITERION
ROUTE_SECONDARY_CRITERION

Paso 3 — Levantar bases de datos
Iniciar PostgreSQL y MongoDB según la implementación del proyecto.

Paso 4 — Ejecutar carga inicial
Correr los scripts o flujo de carga para:

dataset de vuelos
matriz de costos económica
matriz de costos primera clase
matriz de tiempos

Paso 5 — Ejecutar normalización inicial
Correr la rutina que deja todos los vuelos futuros en SCHEDULED.

Paso 6 — Levantar los 3 nodos backend
Iniciar:

NODE_1
NODE_2
NODE_3

Cada uno con:

NODE_ID distinto
puerto distinto
base de datos correspondiente
reloj lógico propio

Paso 7 — Validar endpoints backend
Comprobar que responden correctamente:

flights/search
flights/{flightId}
flights/{flightId}/seats
passengers
reservations
tickets/purchase
tickets/refund/request
tickets/refund/confirm
routes/optimal
dashboard/summary
dashboard/flights
tickets/{ticketId}/pdf

Paso 8 — Validar endpoints internos
Comprobar que responden correctamente:

replicate
ack
reject
seat state
rebuild

Paso 9 — Levantar frontend
Iniciar el frontend una vez que backend y sync ya estén estables.

Paso 10 — Ejecutar pruebas funcionales mínimas
Probar en este orden:

búsqueda de vuelo
resultado de rutas
detalle de vuelo
mapa de asientos
búsqueda o alta de pasajero
reserva
compra
descarga PDF
dashboard
conflicto distribuido
refund request
refund confirm

Paso 11 — Validar comportamiento distribuido
Verificar que:

Lamport cambia
vectorClock cambia
replicate ocurre
ACK o REJECT quedan registrados
un conflicto no deja doble asignación
timeout rechaza operaciones inciertas
refund eventual libera con demora configurable

Paso 12 — Validar convergencia final
Comprobar que los 3 nodos terminan viendo el mismo estado final del asiento luego de una operación crítica o de un conflicto resuelto.



11. Guía de verificación de entregables obligatorios

El proyecto cumple los entregables de la práctica solo si existen estos cinco elementos:

Entregable 1 — Código fuente del sistema
Debe existir código fuente funcional de backend, sincronización y frontend.

Entregable 2 — Documentación técnica
Debe existir documentación técnica suficiente sobre:

arquitectura distribuida
estrategia de sincronización

Esta documentación puede estar en Word o TXT, siempre que esté completa y actualizada.

Entregable 3 — Dashboard funcional
Debe existir dashboard que muestre datos reales del sistema.

Entregable 4 — Archivos PDF de pasajes
Debe existir generación y descarga real de boletos PDF.

Entregable 5 — Evidencia de funcionamiento
Debe existir evidencia comprobable de que el sistema funciona.
La evidencia puede ser:

capturas,
logs,
respuestas de endpoints,
PDF generado,
o pruebas grabadas.



12. Guía de verificación de criterios de evaluación

El proyecto solo puede considerarse alineado con la práctica si cumple también los criterios de evaluación.

12.1 Algoritmos — 30 puntos

Se considera cumplido solo si:

existe Dijkstra implementado
existe TSP o aproximación razonable implementada
se usan matrices de costo y tiempo
el sistema puede calcular rutas por menor costo
el sistema puede calcular rutas por menor tiempo
el backend devuelve costo total y tiempo total
la lógica no asume que todas las rutas tienen retorno

12.2 Experiencia de usuario (UX/UI, multiidioma) — 30 puntos

Se considera cumplido solo si:

el flujo es claro e intuitivo
el usuario puede buscar vuelos
el usuario puede ver rutas
el usuario puede ver detalle de vuelo
el usuario puede ver mapa de asientos
el usuario puede identificarse o registrarse por pasaporte
el usuario puede reservar
el usuario puede comprar
el usuario puede cancelar o devolver
el sistema soporta al menos dos idiomas
la interfaz no obliga al usuario a trabajar con datos crudos o confusos

12.3 Dashboard gerencial — 20 puntos

Se considera cumplido solo si el dashboard muestra, como mínimo:

total de asientos vendidos
total de reservas
disponibilidad por vuelo
ingresos por primera clase
ingresos por clase turística

Además, debe consumir datos reales del backend.

12.4 Sincronización de bases de datos — 10 puntos

Se considera cumplido solo si:

existen 3 nodos
se usan relojes de Lamport
se usan relojes vectoriales
hay replicación entre nodos
hay control de concurrencia
hay resolución de conflictos
un asiento no se asigna dos veces
el sistema rechaza operaciones inciertas por timeout
la devolución confirmada modela consistencia eventual

12.5 Generación de pasajes — 10 puntos

Se considera cumplido en su núcleo si:

el sistema genera PDF real después de una compra válida

El criterio queda más sólido si además existe:

estructura compatible o preparada para extensión tipo Wallet

Regla operativa

PDF es obligatorio.
Wallet no puede desplazar algoritmos, UX/UI, dashboard ni sincronización.
Solo se trabaja después de cerrar correctamente los criterios de mayor puntaje.



13. Checklist final de cumplimiento total

El proyecto se considera completo solo si se puede responder afirmativamente a todo esto:

¿Se cargó el dataset oficial?
¿Se cargaron las matrices de costo y tiempo?
¿Se normalizaron vuelos futuros a SCHEDULED?
¿Se validó coherencia operativa de aeronaves?
¿Existen 3 nodos funcionando?
¿Existen PostgreSQL y MongoDB funcionando?
¿Se implementó Dijkstra?
¿Se implementó TSP o aproximación razonable?
¿Se puede buscar vuelo o ruta?
¿Se puede ver detalle del vuelo?
¿Se puede ver mapa de asientos?
¿Se puede buscar pasajero por pasaporte?
¿Se puede crear pasajero?
¿Se puede reservar?
¿Se puede comprar?
¿Se puede cancelar reserva?
¿Se puede solicitar refund?
¿Se puede confirmar refund?
¿Se genera PDF?
¿Existe dashboard funcional?
¿Se usan Lamport y vector clocks?
¿Existe replicate, ACK y REJECT?
¿Existe timeout distribuido?
¿Se evita doble asignación?
¿Existe consistencia eventual en refund confirm?
¿Los configurables están en un solo archivo fácil de encontrar?
¿La documentación técnica existe y está actualizada?
¿La documentación externa por persona existe y está actualizada?
¿Existe evidencia real de funcionamiento?



14. Conductas prohibidas

Queda prohibido:

dejar configurables importantes hardcodeados,
dejar documentación externa inexistente o vacía,
dejar módulos sin explicar,
dar por terminado un criterio sin probarlo,
hacer frontend real antes de estabilizar backend y sync,
ignorar el conflicto distribuido,
ignorar el timeout,
dar por cumplido el criterio de pasajes sin PDF funcional,
decir que el sistema cumple la práctica si aún no se verificaron entregables y criterios.



15. Resultado esperado de este Documento 7

Si este documento se cumple, el proyecto tendrá:

documentación externa útil y mantenible,
trabajo claro por persona,
stack definido,
configurables centralizados,
una forma clara de ejecutar el sistema cuando ya esté implementado,
y una forma objetiva de verificar si realmente se cumplieron los entregables y criterios de evaluación de la práctica.



16. Instrucción final para cualquier IA o desarrollador

Usa este documento como guía operativa exacta para ejecutar el trabajo por persona, documentarlo externamente, ejecutar el sistema y validar si cumple la práctica.

No lo trates como sugerencia.
Trátalo como criterio operativo obligatorio.

El proyecto solo se considera correcto si:

funciona técnicamente,
está documentado externamente,
puede ejecutarse,
y cumple de forma demostrable los entregables y criterios de evaluación.
