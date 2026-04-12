# CLAUDE.md

## Project
Distributed airline reservation system for **Aerolíneas Rafael Pabón**.

Main objective:
- **Never allow the same seat to be assigned to more than one person at the same time.**

Current project stage:
- **Backend + distributed synchronization come first**
- Frontend should connect only after backend + sync are operational end-to-end

---

## High-Level Architecture
The project is organized into 4 main backend subsystems:

- **`backend_data`**  
  Persistence, ORM/entities, DB connections, dataset loading, seed logic, normalization, aircraft validation.

- **`backend_business`**  
  Public API, business rules, flight/passenger/reservation/ticket flows, route computation, dashboard/PDF endpoints once completed.

- **`sync_logic`**  
  Pure distributed logic: Lamport clocks, vector clocks, event ordering, concurrency detection, deterministic conflict resolution.

- **`sync_runtime`**  
  Operational distributed layer: internal routes, replication, ACK/REJECT handling, timeout enforcement, runtime logging, distributed operation coordination.

Treat these boundaries as strict. Do not casually move responsibilities across modules.

---

## Node Topology
The system has exactly **3 logical nodes**:

- `NODE_1`
- `NODE_2`
- `NODE_3`

Current stack mapping:
- `NODE_1` -> PostgreSQL
- `NODE_2` -> PostgreSQL
- `NODE_3` -> MongoDB

Nodes may run on a single machine for demo purposes, but they must still be treated as distinct distributed nodes.

---

## Non-Negotiable Rules
1. **Seat consistency is the top priority.**
2. Do **not** reimplement Lamport/vector/conflict rules outside `sync_logic`.
3. Do **not** duplicate persistence logic outside `backend_data`.
4. Critical seat-changing operations must not bypass distributed validation once runtime integration is complete.
5. Do **not** hardcode configurable values.
6. Do **not** silently change entity names, field names, API contract names, or node names.
7. If a distributed operation is uncertain, **reject it** rather than risking double assignment.

---

## Distributed Semantics
### Strong consistency operations
These must validate quickly across nodes:
- reserve seat
- buy seat
- cancel reservation
- critical flight-status changes

If validation does not complete within timeout:
- reject the operation
- revert provisional changes

### Refund flow
Refund is **two-step**:

1. **Refund request**
   - seat becomes `REFUND_PENDING`
   - must replicate quickly
   - seat remains blocked

2. **Refund confirm**
   - seat becomes `REFUNDED_AVAILABLE`
   - this is the only operation allowed to propagate with eventual consistency delay

Do **not** treat refund request as immediate seat release.

---

## Routing / Search Rules
- Primary route criterion: **`LOWEST_COST`**
- Secondary route criterion: **`LOWEST_TIME`**
- If no direct route exists, compute route using graph/pathfinding over route data
- Route/cost/time data must remain easy to modify before demo day

The system must also support purchase-origin context:
- user selects where they are buying from
- backend must be ready to consume `entryCity` and `entryNodeId`

---

## Global Conventions
- Technical names are in **English**
- Timestamps must use **UTC epoch milliseconds**
- IDs are transported as **strings**
- Node IDs must remain exactly:
  - `NODE_1`
  - `NODE_2`
  - `NODE_3`
- Public/internal APIs must follow the standard response envelope:
  - `success`
  - `message`
  - `data`
  - `meta`
  - `errors`

Do not introduce alternate naming schemes or alternate response shapes.

---

## Current Project Reality
The project already has an integrated backend branch where:
- `backend_data`
- `backend_business`
- `sync_logic`
- `sync_runtime`

coexist in the same app.

Current confirmed state:
- app boots
- public routes and internal routes are mounted together
- `sync_logic` tests pass
- `sync_runtime` basic tests pass
- backend + sync are integrated structurally

Important:
- The project is **integrated but still incomplete**
- Main gaps are still in:
  - data model completion/alignment
  - real seat data path
  - backend-business to sync-runtime integration
  - replacing provisional in-memory runtime state with real persistence-backed behavior
  - missing refund/PDF/dashboard/test closures

---

## Current Priority Order
Unless a task explicitly says otherwise, work in this order:

1. complete/correct the persistence model and seed pipeline
2. fix real seat seeding/query behavior
3. ensure future-flight normalization and aircraft coherence checks are operational
4. connect `backend_business` to `sync_runtime` for critical seat operations
5. replace provisional in-memory runtime state with real persistence-backed behavior
6. complete refund, PDF, dashboard, and missing public API pieces
7. run real end-to-end backend + sync validation

---

## How Claude Should Work Before Editing Files
Before changing anything:

1. Read this `CLAUDE.md`
2. Read the `README.md` of the subsystem you are going to modify
3. Respect module boundaries
4. Check whether the task affects:
   - data model
   - sync rules
   - API contracts
   - integrated backend + sync behavior
5. If yes, request or inspect the relevant attached documentation/context before making structural changes

Do not assume one local file tells the whole truth of the project.

---

## What Belongs Where
Use this split consistently:

- **Global project rules** -> this `CLAUDE.md`
- **Subsystem implementation details** -> subsystem `README.md`
- **Heavy official docs / temporary task context** -> attach only when needed

Do not duplicate large documentation into this file.

---

## What Not to Do
- Do not rewrite architecture casually
- Do not mix persistence, business, and distributed logic in the same place
- Do not add new parallel endpoint shapes
- Do not bypass configuration files
- Do not move distributed truth into runtime or business modules
- Do not treat temporary debug behavior as final system behavior
- Do not expand this file into a giant project manual

---

## Minimal Change Checklist
Before treating a change as done, verify:

- module boundaries were respected
- official naming/contracts were not broken
- critical seat consistency semantics remain intact
- configurable values still come from config
- no duplicate logic was introduced
- the change fits the current project priority order

---

## Context Strategy
Default working context for Claude Code should be:

- `CLAUDE.md`
- the `README.md` of the module being edited

Additional docs should only be attached when the task specifically needs:
- official data model details
- official sync rules
- official API contracts
- integrated branch status / correction notes
- logs, errors, or task-specific implementation context