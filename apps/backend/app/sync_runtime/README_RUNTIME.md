
---

# `sync_runtime`

```md
# sync_runtime

## Purpose
`sync_runtime` is the operational distributed-execution layer of the airline reservation system.

Its job is to execute the distributed protocol using the logic defined in `sync_logic`.

It is responsible for:
- internal node-to-node endpoints
- replication transport
- ACK / REJECT handling
- distributed timeout enforcement
- runtime logging
- coordinating event confirmation or rollback
- supporting refund eventual-consistency behavior

This module is **not** the source of truth for Lamport, vector clocks, or conflict resolution.
It must consume those rules from `sync_logic`.

---

## Current Real Project Status
`sync_runtime` already exists and has been integrated with `sync_logic`.

Documented integrated status:
- internal runtime structure exists
- `sync_logic` has already been merged into runtime branch
- runtime imports and uses real sync logic
- internal router loads correctly
- 5 internal routes are present
- app boots with public + internal routes mounted together
- basic runtime tests executed
- 5 tests OK

This means `sync_runtime` is already partially operational, but **not finished**.

---

## Scope

### This module does
- expose internal distributed endpoints
- send replication requests to peer nodes
- receive replicated events
- register ACK and REJECT decisions
- enforce distributed timeout rules
- log runtime distributed behavior
- coordinate distributed operations at execution level
- provide refund runtime behavior skeleton / partial implementation

### This module does **not** do
- redefine Lamport logic
- redefine vector clock logic
- redefine causal ordering
- redefine seat conflict resolution
- replace business rules
- replace persistence layer
- provide frontend behavior

---

## Architectural Role
`sync_runtime` sits between:
- `backend_business`
- `sync_logic`
- `backend_data`

It should:
1. receive or be invoked for critical seat-changing operations
2. create / transport distributed events
3. ask peer nodes for distributed validation
4. enforce ACK/REJECT/timeout policy
5. confirm or abort the operation
6. persist runtime artifacts through `backend_data`

Current project status shows this role is only partially completed.
Runtime still contains provisional in-memory pieces that must be replaced with real persistence integration.

---

## Main Files

### `constants.py`
Responsibility:
- centralize runtime constants

Expected contents:
- official node ids
- internal headers (`X-Request-Id`, `X-Node-Id`)
- internal endpoint paths
- ACK / REJECT decision constants
- replication status constants
- relevant event types
- relevant seat states
- log/event names

### `internal_models.py`
Responsibility:
- define internal request/response schemas for runtime endpoints

Expected models include:
- `ReplicateEventRequest`
- `ReplicateEventResponse`
- `AckRequest`
- `AckResponse`
- `RejectRequest`
- `RejectResponse`
- `SeatStateResponse`
- `RebuildStateRequest`
- `RebuildStateResponse`

These must stay aligned with official internal API contracts.

### `internal_errors.py`
Responsibility:
- define specialized runtime exceptions

Documented examples include:
- `SyncRuntimeError`
- `InvalidInternalRequestError`
- `ReplicationError`
- `DistributedTimeoutError`
- `AckRegistrationError`
- `RejectRegistrationError`
- `SeatStateReadError`
- `StateRebuildError`
- `RefundRuntimeError`
- `DistributedOperationAbortError`

### `clients/node_http_client.py`
Responsibility:
- perform node-to-node HTTP communication

Expected duties:
- send `replicate`
- send `ack`
- send `reject`
- query `seat state`
- request `state rebuild`
- validate standard response envelope
- resolve peer base URLs correctly

### `timeout/timeout_policy.py`
Responsibility:
- enforce distributed timeout policy

Expected duties:
- read `DISTRIBUTED_TIMEOUT_SECONDS`
- convert to ms
- measure elapsed time
- compute remaining time
- abort when timeout is exceeded

### `logging_runtime/distributed_logger.py`
Responsibility:
- produce structured runtime logs

Expected logging events:
- replicate sent / received
- ack sent / received
- reject sent / received
- timeout
- operation confirmed
- operation reverted
- refund eventual scheduled
- refund eventual applied

### `services/replication_service.py`
Responsibility:
- coordinate replication to peer nodes

Expected duties:
- resolve peer nodes
- send event to one or multiple peers
- collect responses
- detect failures
- report whether full replication succeeded

### `services/ack_service.py`
Responsibility:
- register and query ACK decisions

Expected duties:
- register ACK
- prevent duplicate ACK from same node
- count ACKs per event
- list nodes that accepted
- clear state when needed

### `services/reject_service.py`
Responsibility:
- register and query REJECT decisions

Expected duties:
- register REJECT
- prevent duplicate REJECT from same node
- count rejects per event
- keep technical reason code/detail
- list rejecting nodes
- clear state when needed

### `services/distributed_operation_service.py`
Responsibility:
- coordinate the main distributed operation flow

Expected duties:
- consume `LamportClock`
- consume `VectorClock`
- build `DistributedEvent`
- prepare replication payloads
- process incoming replicated events
- use official conflict resolution from `sync_logic`
- wait for ACK / REJECT results
- confirm, revert, or abort operation

This is the most important runtime service.

### `routes_internal/events.py`
Responsibility:
- expose internal project routes

Expected routes:
- `POST /internal/v1/events/replicate`
- `POST /internal/v1/events/ack`
- `POST /internal/v1/events/reject`
- `GET /internal/v1/seats/{seatId}/state`
- `POST /internal/v1/state/rebuild`

Current documented state:
- these routes already exist
- router already loads
- responses use standard envelope pattern
- some paths still rely on temporary in-memory state

---

## Current Integrated Runtime Behavior
Documented real integrated state indicates:

What is already working:
- runtime module structure exists
- internal router loads
- sync logic is imported and used
- basic distributed operation tests pass
- app boots with internal routes present
- `/health` and internal seat-state route respond

What is still provisional:
- some seat/event state is still stored in memory
- persistence-backed distributed flow is not fully closed
- backend business operations are not yet fully invoking runtime for all critical seat transitions

---

## Required Distributed Semantics
This module must enforce the project’s official distributed behavior.

### Strong consistency operations
These must require coordinated validation across nodes:
- reserve seat
- buy seat
- cancel reservation
- critical flight-status changes

If distributed validation cannot complete within timeout:
- operation must be rejected
- provisional state must be reverted

### Refund flow
Refund must be handled in two phases:

1. `REQUEST_TICKET_REFUND`
   - ticket becomes `REFUND_PENDING`
   - seat becomes `REFUND_PENDING`
   - this must replicate quickly
   - seat must remain blocked

2. `CONFIRM_TICKET_REFUND`
   - ticket becomes `REFUNDED`
   - seat becomes `REFUNDED_AVAILABLE`
   - this is the only flow allowed to propagate with configurable eventual consistency delay

Runtime must never treat refund as immediate seat release.

---

## Expected Integration with Other Modules

### With `sync_logic`
Runtime must import and use:
- Lamport
- vector clocks
- distributed event structure
- event ordering
- conflict resolution

Runtime must not duplicate those rules.

### With `backend_data`
Runtime needs real persistence integration for:
- `Seat`
- `DistributedEvent`
- `SyncReplicaLog`
- `Reservation`
- `Ticket`

Current project status says this is still incomplete and must be finished.

### With `backend_business`
Business layer must invoke runtime for critical seat-changing actions:
- reservation
- purchase
- reservation cancel
- refund request
- refund confirm

Current status indicates this integration point is still incomplete.

---

## Current Known Gaps
Claude Code should treat the following as active correction targets.

### 1. In-memory provisional state still exists
Current runtime still uses temporary in-memory structures in some areas for:
- seat state
- replicated events
- ACK / REJECT tracking

Those must be replaced or backed by real persistence.

### 2. Persistence-backed runtime is not complete
Runtime must eventually persist:
- real seat reads/writes
- real distributed events
- real sync replica logs
- real reservation/ticket state transitions

### 3. Full business-to-runtime integration is incomplete
Backend and sync coexist, but the full critical-operation flow is not yet closed end-to-end.

### 4. Refund runtime still needs completion
The runtime must fully support:
- refund request
- refund confirm
- delay scheduling / handling
- real blocked-seat semantics during `REFUND_PENDING`

---

## Current Tests
Documented test:
- `tests/test_distributed_operation_service.py`

Documented result:
- 5 tests OK

Also documented:
- syntax checks passed
- imports passed
- router loads correctly
- 5 internal routes are present

---

## Common Mistakes to Avoid
- reimplementing conflict rules locally instead of calling `sync_logic`
- keeping in-memory state as final truth
- pushing business workflow logic into runtime instead of orchestrating with `backend_business`
- changing internal contracts without updating all peers
- using runtime as a substitute for proper persistence modeling

---

## What Claude Code Should Assume
When editing this module, assume:
1. this module is already partially integrated and should be evolved, not rewritten blindly
2. `sync_logic` is the authority for ordering/conflict rules
3. `backend_data` must become the persistence backend for runtime operations
4. `backend_business` must eventually call runtime for critical seat changes
5. refund semantics are two-step and must remain compliant with project rules
6. the highest priority is preventing double assignment while preserving deterministic convergence

---

## Priority Correction Targets
For project alignment, the main pending tasks in this module are:

1. replace provisional in-memory runtime state with real persistence access
2. persist real `DistributedEvent` records
3. persist real `SyncReplicaLog` records
4. read and update real `Seat` / `Reservation` / `Ticket` state
5. complete refund runtime flow
6. finalize business-to-runtime invocation path
7. support end-to-end distributed tests across backend + sync

---

## Short Summary
`sync_runtime` is already present, integrated, and partially working.
It should remain the operational execution layer for:
- internal routes
- replication
- ACK / REJECT
- timeout
- distributed operation coordination

Do not move Lamport/vector/conflict truth into this module.
Instead, finish connecting it to real persistence and real business invocation paths.