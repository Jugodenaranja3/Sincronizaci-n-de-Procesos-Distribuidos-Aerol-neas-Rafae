# backend_business

## Purpose
`backend_business` is the public business/application layer of the distributed airline reservation system.

It is responsible for:
- public API endpoints under `config.app_settings.API_V1_PREFIX` (currently `/api/v1`)
- business rules for flights, passengers, reservations, ticket purchase, cancellation, refund flow
- route computation (currently Dijkstra-based; TSP still pending/finalization required)
- standard response envelope generation
- integration point where business operations must eventually call distributed synchronization (`sync_runtime`) for critical seat operations

This module is **not** the persistence layer and **must not** reimplement distributed logic already defined in `sync_logic`.

---

## Current Real Project Status
This module already exists in an integrated branch together with:
- `backend_data`
- `sync_logic`
- `sync_runtime`

The integrated app already:
- boots successfully with FastAPI
- mounts public routes and internal sync routes in the same app
- responds to `/health`
- responds to `/api/v1/ping`
- responds to public flight detail routes
- responds to internal seat-state routes

However, `backend_business` is **not complete yet**.

### Already implemented
- public router in `api.py`
- business services in `services.py`
- Pydantic schemas and response envelope in `schemas.py`
- flight search
- flight detail
- passenger lookup
- passenger create/idempotent lookup
- reservation create
- ticket purchase
- reservation cancel
- flight passenger listing
- route computation using graph logic / Dijkstra
- standard JSON envelope pattern

### Confirmed missing or incomplete
- full contract alignment with the official API spec
- refund request endpoint
- refund confirm endpoint
- ticket PDF endpoint
- dashboard summary endpoint
- dashboard flights endpoint
- final TSP/alternative route logic required by practice
- full business-to-sync integration for critical seat operations
- tests for backend_business
- some envelope inconsistencies detected in integrated validation
- seats endpoint is mounted but current data population/query path is still incomplete in practice (`data: []` observed in real tests)

---

## Module Boundaries

### This module may do
- validate business preconditions
- orchestrate public use cases
- call `backend_data` for reads/writes
- compute routes
- prepare standardized API responses
- trigger distributed synchronization for critical operations

### This module must not do
- open raw DB connections directly outside `backend_data`
- implement Lamport clocks
- implement vector clocks
- implement conflict resolution rules
- implement HTTP replication between nodes
- keep temporary distributed state in memory as final source of truth
- bypass `sync_runtime` for critical seat state changes once sync integration is completed

---

## Source of Truth and Dependencies

### Depends on
- `backend_data`
  - SQLAlchemy session factory
  - repositories
  - ORM/domain models
  - persistent entities
- `config/app_settings.py`
  - all business configurables
- `app/settings.py`
  - runtime/environment configuration
- later: `sync_runtime`
  - for reserve/purchase/cancel/refund critical distributed flow

### Must not redefine
- model/entity structure already defined in official docs
- distributed event ordering rules
- ACK/REJECT rules
- timeout rules
- refund eventual consistency semantics

---

## Important Official Constraints That This Module Must Respect

### Routing logic
- primary route criterion: `LOWEST_COST`
- secondary route criterion: `LOWEST_TIME`
- if no direct route exists, route computation must use graph-based pathfinding over the route matrix
- route data must remain easy to modify before demo day (matrix updates, added/removed direct flights, changed prices)

### Entry node / purchase origin
Frontend will eventually send where the user is buying from (ex: La Paz, Ukraine, Beijing).
This should determine the initial node context / entry node.
`backend_business` must be ready to consume:
- `entryCity`
- `entryNodeId`

### Critical seat operations
The following operations must ultimately go through distributed validation:
- reserve seat
- buy seat
- cancel reservation
- refund request
- refund confirm

Until that integration is completed, this module is structurally present but not yet fully aligned with the required distributed behavior.

### Refund semantics
Business logic must reflect the required two-step refund model:
1. `REQUEST_TICKET_REFUND`
   - seat becomes `REFUND_PENDING`
   - this must replicate quickly
   - seat cannot be reused
2. `CONFIRM_TICKET_REFUND`
   - seat becomes `REFUNDED_AVAILABLE`
   - this is the only step that may propagate with eventual consistency delay (configurable, default 15 minutes)

---

## Current Files

### `api.py`
Public FastAPI router.
Contains public endpoints currently mounted in the app.

### `services.py`
Business services / application logic.
Currently includes flight queries and route computation.
This file will need refactoring/extension for:
- refund
- dashboard
- PDF flow orchestration
- sync integration hooks

### `schemas.py`
Pydantic request/response models and standard response envelope.
Needs to remain aligned with the official project contracts.

---

## Current Public API Surface (Real/Observed)
These routes are already documented as existing in the current implementation/docs, though some need contract alignment:

- `GET /api/v1/ping`
- `GET /api/v1/flights/search`
- `GET /api/v1/flights/{flightId}`
- `GET /api/v1/flights/{flightId}/seats`
- `GET /api/v1/passengers/by-passport`
- `POST /api/v1/passengers`
- `POST /api/v1/reservations`
- `POST /api/v1/tickets/purchase`
- `POST /api/v1/reservations/{reservationId}/cancel`
- `GET /api/v1/flights/{flightId}/passengers`
- `GET /api/v1/routes/optimal`

### Still missing / not closed
- refund request
- refund confirm
- dashboard endpoints
- PDF endpoint
- final official contract alignment for all endpoints

---

## Current Known Divergences vs Official Project Definition

Claude Code should treat these as **real correction targets**, not as final correct behavior.

### 1. Entity/model coverage is incomplete
Official project requires more entities than the subset currently visible in `backend_business` + `backend_data`.
Missing/unfinished coverage impacts business correctness for:
- aircraft / aircraft model
- distributed node modeling
- replica logs
- flight status history
- route query persistence

### 2. Seats are not yet operationally complete
Integrated real test showed seats route responding but returning empty data.
This means one or more of these is incomplete:
- seat seeding
- seat persistence
- seat query path
- seat-flight linkage

### 3. Business operations are not yet fully connected to sync runtime
Current integrated state shows backend and sync coexisting, but not yet fully executing the real distributed flow for all critical seat operations.

### 4. Refund flow is not fully implemented
Business endpoints and persistence behavior still need completion for:
- refund request
- refund confirm
- state transitions
- seat lock semantics
- eventual release

### 5. API contract alignment still needs hardening
Official spec includes exact field names, ids as strings, UTC epoch timestamps, `meta`, `errors`, and exact request/response shapes.
Current module must be corrected to fully match that.

---

## Required Next Changes in This Module
These are the most important pending actions for `backend_business`.

### Priority 1
Connect critical business operations to real distributed runtime:
- reservation
- purchase
- reservation cancel
- refund request
- refund confirm

### Priority 2
Complete public API missing features:
- refund endpoints
- dashboard endpoints
- PDF endpoint
- route/TSP completion as needed

### Priority 3
Refactor public request/response contracts to match official project spec exactly.

### Priority 4
Ensure route logic remains configurable and matrix-driven, not hardcoded.

### Priority 5
Support corrected seeded data model:
- aircraft model
- aircraft
- seats
- passengers with international names/Unicode
- reservations/tickets generated from seat-state distributions

---

## Operational Expectations for Claude Code
If Claude Code edits this module, it should assume:

1. `backend_data` is the only allowed place for persistence mechanics.
2. `sync_logic` is the only source of truth for Lamport/vector/conflict logic.
3. `sync_runtime` is the execution layer for distributed validation.
4. `backend_business` should become the orchestration point that:
   - validates business rules
   - invokes sync runtime for critical seat changes
   - finalizes business state only after distributed acceptance
5. public endpoints should be made ready so frontend can connect without redesign later.

---

## Quick Local Run
With DB containers running and data loaded:

```bash
cd apps/backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Quick Smoke Requests

Use these as minimal checks during iteration:

Ping
curl http://127.0.0.1:8000/api/v1/ping
Flight search
curl "http://127.0.0.1:8000/api/v1/flights/search?origin=ATL&destination=LON&limit=20"
Flight detail
curl http://127.0.0.1:8000/api/v1/flights/<flightId>
Seats by flight
curl http://127.0.0.1:8000/api/v1/flights/<flightId>/seats
Passenger lookup
curl "http://127.0.0.1:8000/api/v1/passengers/by-passport?passportNumber=P1234567"
Passenger create
curl -X POST http://127.0.0.1:8000/api/v1/passengers \\
  -H "Content-Type: application/json" \\
  -d '{
    "passportNumber": "P1234567",
    "fullName": "Nombre Apellido",
    "email": "correo@example.com"
  }'
Reservation create
curl -X POST http://127.0.0.1:8000/api/v1/reservations \\
  -H "Content-Type: application/json" \\
  -d '{
    "flightId": "<uuid-vuelo>",
    "seatNumber": "10C",
    "passportNumber": "P1234567",
    "fullName": "Nombre Apellido",
    "email": "correo@example.com"
  }'
Ticket purchase
curl -X POST http://127.0.0.1:8000/api/v1/tickets/purchase \\
  -H "Content-Type: application/json" \\
  -d '{
    "flightId": "<uuid-vuelo>",
    "seatNumber": "10C",
    "passportNumber": "P1234567",
    "fullName": "Nombre Apellido",
    "email": "correo@example.com"
  }'
Reservation cancel
curl -X POST http://127.0.0.1:8000/api/v1/reservations/<reservationId>/cancel
Route computation
curl "http://127.0.0.1:8000/api/v1/routes/optimal?origin=ATL&destination=LAX"
Expected JSON Envelope Shape

All public JSON responses should converge to the official project envelope:

{
  "success": true,
  "message": "Human readable message",
  "data": {},
  "meta": {
    "requestId": "REQ-YYYYMMDD-000001",
    "nodeId": "NODE_1",
    "physicalTimestamp": 1712198400000,
    "lamportTime": 12,
    "vectorClock": [12, 4, 7]
  },
  "errors": []
}

Current implementation may still differ in some routes; this is a correction target.

Recommended Related Docs
docs/trabajo-persona-1-y-2.md
docs/api-index.md
project official docs for architecture, data model, sync rules, API contracts, and integration status