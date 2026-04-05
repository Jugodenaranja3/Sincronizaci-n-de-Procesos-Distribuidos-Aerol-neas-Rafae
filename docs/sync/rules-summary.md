# Sync Rules Summary

## Purpose
Este módulo define la lógica distribuida pura del sistema de reservas aéreas:
- reloj Lamport
- vector clocks
- estructura DistributedEvent
- comparación causal
- detección de concurrencia
- desempate oficial
- resolución lógica de conflictos
- rechazo de doble asignación

No implementa:
- endpoints HTTP
- persistencia
- replicate / ack / reject
- timeout operativo
- logs de replicación
- frontend

---

## Official Nodes
Los nodos válidos del sistema son:
- NODE_1
- NODE_2
- NODE_3

---

## Lamport Clock
### Regla local
Antes de registrar un evento local:
- `lamportClock = lamportClock + 1`

### Regla remota
Al recibir un evento remoto con `receivedLamportTime`:
- `lamportClock = max(localLamportClock, receivedLamportTime) + 1`

### Uso
Lamport se usa para:
- auditoría lógica
- soporte al orden total
- desempate entre eventos concurrentes

---

## Vector Clock
El vector clock es fijo de 3 posiciones:
- posición 0 → NODE_1
- posición 1 → NODE_2
- posición 2 → NODE_3

### Evento local
El nodo incrementa solo su posición.

### Evento remoto
Al recibir un vector remoto:
1. se hace merge posición a posición con `max(local, remote)`
2. luego el nodo incrementa su propia posición

### Uso
Vector clock se usa para:
- detectar causalidad
- detectar concurrencia
- reconstruir orden global consistente

---

## DistributedEvent
Cada operación distribuida relevante se representa con un `DistributedEvent`.

Campos principales:
- `id`
- `eventType`
- `entityType`
- `entityId`
- `flightId`
- `seatId`
- `reservationId`
- `ticketId`
- `passengerId`
- `originNodeId`
- `targetNodeId`
- `lamportTime`
- `vectorClock`
- `physicalTimestamp`
- `payloadJson`
- `eventStatus`
- `conflictFlag`
- `conflictResolutionNote`

---

## Event Types Used
- `SEAT_RESERVED`
- `SEAT_SOLD`
- `RESERVATION_CANCELLED`
- `TICKET_REFUND_REQUESTED`
- `TICKET_REFUNDED`
- `FLIGHT_STATUS_UPDATED`
- `PASSENGER_CREATED`

---

## Causality and Concurrency
Dados dos eventos A y B:

### A ocurre antes que B
A → B si:
- para toda posición i: `VA[i] <= VB[i]`
- y existe al menos una posición j donde `VA[j] < VB[j]`

### Concurrencia
A || B si:
- A no es menor o igual que B
- y B no es menor o igual que A

### Igualdad
Se consideran iguales en causalidad si ambos vector clocks son exactamente iguales.

---

## Official Tiebreaker
Si dos eventos son concurrentes, se aplica exactamente este desempate:

1. menor `lamportTime`
2. si empatan, menor `originNodeId`
   - `NODE_1 < NODE_2 < NODE_3`
3. si empatan, menor `eventId` en orden lexicográfico

No se permite otro criterio.

---

## Same-Seat Conflict Rules
Se considera conflicto lógico cuando dos eventos incompatibles afectan el mismo asiento del mismo vuelo.

### Casos incompatibles típicos
- `SEAT_RESERVED` vs `SEAT_RESERVED`
- `SEAT_RESERVED` vs `SEAT_SOLD`
- `SEAT_SOLD` vs `SEAT_SOLD`
- `TICKET_REFUND_REQUESTED` vs nuevo intento de asignación

### Caso permitido
No se considera conflicto de doble asignación cuando:
- es el mismo asiento
- es el mismo pasajero
- y la transición es `SEAT_RESERVED -> SEAT_SOLD`

---

## Conflict Resolution
### Si hay causalidad
- gana el evento anterior
- el posterior se reevalúa sobre el nuevo estado
- si ya no aplica, se rechaza

### Si hay concurrencia
- se aplica el desempate oficial
- se define ganador y perdedor
- el perdedor queda rechazado

### Resultado esperado
- nunca pueden consolidarse dos asignaciones incompatibles sobre el mismo asiento
- si existe riesgo de doble asignación, el evento perdedor se rechaza

---

## Refund Special Rule
Si existe `TICKET_REFUND_REQUESTED`:
- el asiento queda bloqueado
- no debe aceptarse una nueva asignación mientras esté en estado de refund pendiente

La lógica de propagación eventual la manejará `sync_runtime`, no `sync_logic`.

---

## Outputs Exposed by sync_logic
Este módulo deja listos para consumo por `sync_runtime`:
- `LamportClock`
- `VectorClock`
- `DistributedEvent`
- comparación de vector clocks
- detección de causalidad
- detección de concurrencia
- desempate oficial
- resolución lógica de conflictos de asiento

---

## Test Coverage
Pruebas lógicas implementadas:
- Lamport local
- Lamport remoto
- vector local
- vector remoto
- serialización y deserialización
- creación de `DistributedEvent`
- causalidad
- concurrencia
- desempate
- conflicto entre dos eventos sobre el mismo asiento
- bloqueo por refund pending
- prevención lógica de doble asignación