Guía para responsable de dashboard
Objetivo
Esta guía está pensada para la persona que hará el dashboard. La meta es construir un panel que consuma directamente del backend actual y represente lo que pide la práctica, usando primero lo que ya existe y señalando lo que todavía deberá inferirse o componerse desde frontend.
---
1. Principio importante
El dashboard debe consumir solo `NODE_1` o `NODE_2`.
No usar `NODE_3` para dashboard principal
Aunque `NODE_3` guarda eventos y matrices, hoy:
no es nodo completo de negocio,
no tiene contadores equivalentes de vuelo,
no debe considerarse fuente principal del dashboard.
Recomendación
Usar por defecto:
`NODE_1` (`http://localhost:8001`)
o
`NODE_2` (`http://localhost:8002`)
---
2. Endpoints backend que ya existen y sirven al dashboard
2.1 Resumen general
```http
GET /api/v1/dashboard/summary
```
Uso
Este endpoint debe alimentar:
tarjetas KPI
indicadores globales
resumen inicial del dashboard
Datos esperados
Incluye conteos agregados como:
total de vuelos
vuelos con seats
vuelos sin seats
total de seats
seats por estado
tickets por estado
Ideal para mostrar
totalFlights
flightsWithSeats
flightsWithoutSeats
seatsAvailable
seatsReserved
seatsSold
seatsRefundPending
seatsRefundedAvailable
ticketsPaid
ticketsRefundPending
ticketsRefunded
---
2.2 Lista de vuelos para panel operativo
```http
GET /api/v1/dashboard/flights?limit=50&onlyWithSeats=true
```
Uso
Debe alimentar:
tablas de vuelos
panel operativo por vuelo
detalle rápido de ocupación
Datos esperados
Por vuelo:
id
flightCode
originAirportCode
destinationAirportCode
scheduledDepartureUtcMs
status
economySeatsTotal
firstClassSeatsTotal
economySeatsAvailable
firstClassSeatsAvailable
economySeatsSold
firstClassSeatsSold
economySeatsReserved
firstClassSeatsReserved
---
2.3 Detalle de vuelo
```http
GET /api/v1/flights/{flightId}
```
Uso
Puede complementar el dashboard cuando se seleccione un vuelo específico.
Ideal para
vista de detalle
drawer lateral
modal de inspección de un vuelo
---
2.4 Mapa de asientos
```http
GET /api/v1/flights/{flightId}/seats
```
Uso
Permite mostrar visualmente:
libres
reservados
vendidos
refund pending / refunded si aparecen
Esto es útil tanto en dashboard como en la interfaz de venta.
---
2.5 Lista de pasajeros
```http
GET /api/v1/flights/{flightId}/passengers
```
Uso
Puede alimentar la sección de:
listas de pasajeros
pasajeros por vuelo
autocompletado administrativo o consulta rápida
---
3. Cómo mapear lo que pide la práctica al backend actual
Las capturas que compartiste del dashboard piden varias cosas. Aquí está cómo aterrizarlas.
---
3.1 Sincronización y consistencia (métricas técnicas)
En la captura aparecen tres ideas:
delay de sincronización
conflictos de concurrencia
estado global consistente
Lo que existe hoy directamente
No hay un endpoint único ya listo que entregue exactamente esos tres KPIs empaquetados.
Lo que sí existe en backend
eventos distribuidos
flujos strong/eventual consistency
ACK/REJECT internos
delay de refund configurable
logs/eventos en nodos
Qué puede hacer frontend/dashboard ahora
Opción mínima realista
Mostrar esta sección como:
indicador descriptivo basado en configuración
o con métricas derivadas si el backend después expone endpoints adicionales
Mientras tanto
Se puede mostrar:
`DISTRIBUTED_TIMEOUT_SECONDS`
`REFUND_PROPAGATION_DELAY_MINUTES`
estado de nodos (si se expone con ping o un endpoint técnico)
resumen textual del modelo de consistencia
Recomendación práctica
No inventar datos falsos.
Si no existe endpoint técnico de sincronización listo, presentar esta sección como:
“estado técnico configurado”
y no como un gráfico numérico inventado
---
3.2 Ubicación de compra / datos geográficos
La práctica pide:
desde qué ciudad o país compran
rutas más solicitadas
Lo que backend tiene hoy
`entryCity`
`entryNodeId`
en compra y reserva como metadata de auditoría
Qué implica
Si frontend envía `entryCity`, esa información queda registrada en el evento del nodo origen.
Lo que puede hacer dashboard
Cuando existan eventos suficientes, se podría construir:
conteo por ciudad de compra
mapa o tabla por región
distribución por nodo de entrada
Nota importante
Hoy no hay un endpoint “analytics de entryCity” ya listo.
Así que esta parte requiere:
o backend extra en el futuro,
o consumo desde una fuente/eventos si se habilita más adelante.
---
3.3 Disponibilidad de flota
La práctica pide:
estado de 50 aviones
modelos
capacidad operativa
Qué debe hacer el encargado del dashboard
Primero revisar con el encargado backend:
qué endpoint o tabla expone realmente flota/modelos
Situación actual
Sabemos que el backend tiene modelos y flota cargados a nivel de datos, pero no quedó descrito un endpoint público específico de flota en la auditoría final.
Recomendación
Si no existe endpoint público aún:
marcar esta sección como pendiente de exposición desde backend,
o coordinar que se use un endpoint nuevo si se necesita sí o sí.
---
3.4 Listas de pasajeros
Esto sí puede construirse con:
```http
GET /api/v1/flights/{flightId}/passengers
```
Ideal para mostrar
nombre
pasaporte
email si corresponde
Y además, cuando se cargue `passengers.csv`, esta sección ya tendrá más sentido administrativo.
---
4. Propuesta de estructura del dashboard
4.1 Bloque superior — KPIs
Consumir de:
```http
GET /api/v1/dashboard/summary
```
Tarjetas sugeridas:
Total de vuelos
Vuelos con asientos
Seats disponibles
Seats reservados
Seats vendidos
Tickets pagados
Tickets con refund pendiente
Tickets refundados
---
4.2 Tabla de vuelos
Consumir de:
```http
GET /api/v1/dashboard/flights?limit=50&onlyWithSeats=true
```
Columnas sugeridas:
código de vuelo
origen
destino
salida programada
estado del vuelo
total económica
disponibles económica
reservados económica
vendidos económica
total first
disponibles first
reservados first
vendidos first
---
4.3 Panel de detalle por vuelo
Secuencia sugerida:
seleccionar vuelo en tabla
llamar:
```http
GET /api/v1/flights/{flightId}
GET /api/v1/flights/{flightId}/seats
GET /api/v1/flights/{flightId}/passengers
```
Esto permitiría mostrar:
resumen del vuelo
mapa de asientos
lista de pasajeros
---
4.4 Sección técnica / distribuida
Mostrar como bloque informativo o semitécnico:
timeout distribuido
delay de refund
nodos activos
nota sobre strong consistency / eventual consistency
Si luego backend expone más métricas técnicas, reemplazar esta vista estática por datos vivos.
---
5. Cómo conectar el dashboard al backend
5.1 Base URL recomendada
Usar una sola base URL para negocio, por ejemplo:
```text
http://localhost:8001
```
o
```text
http://localhost:8002
```
No usar
```text
http://localhost:8003
```
para dashboard principal.
---
5.2 Ejemplos de fetch
Summary
```ts
const res = await fetch("http://localhost:8001/api/v1/dashboard/summary");
const json = await res.json();
```
Flights
```ts
const res = await fetch("http://localhost:8001/api/v1/dashboard/flights?limit=50&onlyWithSeats=true");
const json = await res.json();
```
Detail
```ts
const res = await fetch(`http://localhost:8001/api/v1/flights/${flightId}`);
const json = await res.json();
```
Seats
```ts
const res = await fetch(`http://localhost:8001/api/v1/flights/${flightId}/seats`);
const json = await res.json();
```
Passengers
```ts
const res = await fetch(`http://localhost:8001/api/v1/flights/${flightId}/passengers`);
const json = await res.json();
```
---
6. Qué todavía puede faltar para el dashboard
Estas son las posibles faltas reales que el responsable debe tener presentes:
6.1 No usar NODE_3
Porque no tiene la API completa de negocio.
6.2 Flota/modelos
Si no hay endpoint público de flota, habrá que coordinar con backend.
6.3 Analytics por ciudad de compra
`entryCity` existe como metadata, pero no hay endpoint final de analytics listo.
6.4 Métricas distribuidas finas
No hay un endpoint consolidado que ya entregue “delay real”, “conflictos resueltos”, “global consistency” en forma dashboard-friendly.
---
7. Entregable esperado del responsable de dashboard
Debe dejar una interfaz que:
consuma solo `NODE_1` o `NODE_2`
muestre KPIs globales
muestre tabla de vuelos
permita inspeccionar un vuelo
muestre mapa de asientos y lista de pasajeros
represente de forma honesta las métricas técnicas, sin inventar datos no expuestos
---
8. Checklist sugerido
[ ] conectar `dashboard/summary`
[ ] conectar `dashboard/flights`
[ ] conectar `flights/{id}`
[ ] conectar `flights/{id}/seats`
[ ] conectar `flights/{id}/passengers`
[ ] no usar `NODE_3`
[ ] coordinar con backend si falta endpoint de flota
[ ] coordinar si se necesita analytics de `entryCity`
[ ] diseñar sección técnica sin inventar métricas



