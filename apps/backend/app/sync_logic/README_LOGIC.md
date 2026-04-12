# sync_logic

## Purpose
`sync_logic` is the pure distributed-logic layer of the airline reservation system.

Its job is to provide the deterministic rules required to:
- maintain Lamport clocks
- maintain vector clocks
- build and validate distributed events
- determine causal order
- detect concurrency
- resolve seat-level conflicts deterministically
- prevent double assignment of the same seat

This module is intentionally **pure logic**.
It must not depend on HTTP routing, database persistence, frontend code, or runtime replication transport.

---

## Current Real Project Status
`sync_logic` already exists, is integrated into the project, and has been tested independently.

Documented current status:
- integrated into the backend + sync branch
- consumed by `sync_runtime`
- 42 tests executed
- 42 tests OK

This means `sync_logic` is **not a draft**.
It already acts as the source of truth for:
- Lamport
- vector clocks
- event ordering
- concurrency detection
- conflict resolution

---

## Scope

### This module does
- Lamport clock logic
- vector clock logic
- distributed event structure/validation
- causal comparison between events
- concurrency detection
- official tie-break ordering
- seat conflict resolution

### This module does **not** do
- HTTP endpoints
- public API logic
- replication transport
- ACK / REJECT transport
- distributed timeout policy
- database writes
- MongoDB/PostgreSQL access
- frontend behavior
- business orchestration

---

## Architectural Role
`sync_logic` is the **single source of truth** for distributed decision rules.

Other modules must consume it instead of reimplementing its logic.

In particular:
- `backend_business` must not implement its own Lamport / vector ordering
- `sync_runtime` must not create a second version of conflict resolution
- `backend_data` must not contain causal ordering logic

---

## Main Files

### `lamport_clock.py`
Responsibility:
- maintain Lamport logical time for `NODE_1`, `NODE_2`, and `NODE_3`

Expected behavior:
- initialize local Lamport clock
- increment on local event
- merge/update on remote event receive
- expose current Lamport value

### `vector_clock.py`
Responsibility:
- maintain fixed-size vector clocks for the 3-node system

Expected behavior:
- initialize `[0,0,0]`
- increment only local node slot on local event
- merge remote vector clock using element-wise max
- increment local slot after merge
- serialize/deserialize safely

### `distributed_event.py`
Responsibility:
- define the formal distributed event structure used by the project

Expected behavior:
- validate `eventType`
- validate `originNodeId`
- validate `vectorClock`
- serialize to dict
- rebuild from dict
- expose utilities such as whether two events affect the same seat

### `event_ordering.py`
Responsibility:
- provide causal and concurrency comparisons

Expected behavior:
- compare vector clocks
- classify event relation as:
  - BEFORE
  - AFTER
  - EQUAL
  - CONCURRENT
- expose helpers such as:
  - `happens_before`
  - `happens_after`
  - `are_concurrent`

### `conflict_resolution.py`
Responsibility:
- resolve conflicts between incompatible events on the same seat

Expected behavior:
- determine whether two events are incompatible
- apply official winner-selection rule:
  1. lower `lamportTime`
  2. lower `originNodeId`
  3. lower `eventId`
- return winner and loser
- expose project-level rejection reason codes such as:
  - `SEAT_ALREADY_RESERVED`
  - `SEAT_ALREADY_SOLD`
  - `SEAT_REFUND_PENDING`

---

## Official Ordering Rules This Module Must Respect

### Causality
Vector clocks are the primary source of causal ordering.

For events `A` and `B`:
- `A -> B` if all positions in `A.vectorClock` are `<=` the corresponding positions in `B.vectorClock`, and at least one is strictly smaller
- otherwise, if neither dominates the other, the events are concurrent

### Concurrency
Concurrency must be detected using vector clocks, not physical timestamps.

### Tie-break for concurrent incompatible events
If two incompatible seat events are concurrent, winner must be chosen by:
1. smaller `lamportTime`
2. smaller `originNodeId`
3. smaller `eventId`

This ordering must remain stable across all nodes.

---

## Seat Conflict Semantics
This module must preserve the project’s highest-priority rule:

> The same seat must never end up reserved or sold to more than one person at the same time.

That means:
- two incompatible winning states must never both be applied
- if one event wins and leaves seat as `RESERVED` or `SOLD`, the competing incompatible event must lose
- concurrency resolution must be deterministic and reproducible

---

## Dependencies
This module should remain lightweight and logic-focused.

It may depend on:
- Python standard library
- internal constants/types if kept local to the module

It should not depend on:
- FastAPI
- SQLAlchemy sessions
- MongoDB client
- HTTP clients
- app bootstrapping
- frontend artifacts

---

## Expected Consumers

### `sync_runtime`
Must import the real logic from this module and use it directly.

Recommended usage pattern:

```python
from apps.backend.app.sync_logic.lamport_clock import LamportClock
from apps.backend.app.sync_logic.vector_clock import VectorClock
from apps.backend.app.sync_logic.distributed_event import DistributedEvent
from apps.backend.app.sync_logic.event_ordering import (
    compare_vector_clocks,
    happens_before,
    happens_after,
    are_concurrent,
)
from apps.backend.app.sync_logic.conflict_resolution import (
    resolve_seat_conflict,
    choose_winner_for_concurrent_events,
)
backend_business

Should never reimplement ordering or conflict rules.
It should only trigger business actions and delegate distributed validation to runtime + sync logic.

Current Tests

Documented tests:

test_lamport_clock.py
test_vector_clock.py
test_distributed_event.py
test_event_ordering.py
test_conflict_resolution.py

Documented command:

python -m unittest discover -s apps/backend/app/sync_logic/tests -p "test_*.py" -v

Documented result:

42 tests OK
Known Good State

At this stage, sync_logic is considered logically ready.

What is already solid:

Lamport behavior
vector clock behavior
distributed event structure
causal ordering
concurrency detection
deterministic seat conflict resolution
Known Project-Level Gaps Outside This Module

These are not sync_logic problems, but they matter for integration:

sync_runtime still has provisional in-memory state in some paths
backend_business is not yet fully connected to distributed runtime for all critical operations
real persistence integration for distributed events/logs is still incomplete
end-to-end tests across backend + sync are still pending

Claude Code should not “fix” those by polluting this module with persistence or HTTP logic.

Common Mistakes to Avoid
reimplementing conflict logic in sync_runtime
using physical timestamps for causal ordering
embedding DB access into this module
changing node names or event field names and breaking project contracts
adding business workflow logic here instead of keeping it pure
What Claude Code Should Assume

When editing this module, assume:

this is the canonical distributed-logic layer
changes here affect conflict correctness globally
this module must remain deterministic and side-effect-light
if another module needs wrappers, wrappers belong outside sync_logic
preserving compatibility with existing tests is important
Short Summary

sync_logic is already implemented and tested.
It should remain the project’s single source of truth for:

Lamport
vector clocks
ordering
concurrency
seat conflict resolution

Do not move runtime, persistence, or business orchestration into this module.
