# backend_data

## Purpose
`backend_data` is the persistence and data-loading layer of the distributed airline reservation system.

It is responsible for:
- PostgreSQL connectivity for `NODE_1` and `NODE_2`
- MongoDB connectivity for `NODE_3`
- ORM/entity definitions
- dataset loading and seeding
- initial normalization routines
- aircraft coherence validation
- exposing persistence primitives for `backend_business` and `sync_runtime`

This module is the only valid place for:
- database connection factories
- ORM/data models
- repository primitives
- CSV loading/seeding logic
- persistence-oriented normalization and validation support

It is **not** the place for:
- public business logic
- distributed conflict rules
- Lamport/vector clock logic
- HTTP API contracts
- frontend logic

---

## Current Real Project Status
This module already exists and is integrated with:
- `backend_business`
- `sync_logic`
- `sync_runtime`

The integrated application can already:
- import `backend_data` correctly
- boot FastAPI successfully
- connect to PostgreSQL and MongoDB
- load the official flights dataset
- expose public and internal routes from the same app

However, `backend_data` is **not yet final** and still requires structural corrections.

### Already implemented / documented
- database/session factory layer
- PostgreSQL + MongoDB connection support
- ORM model definitions for a subset of official entities
- CSV loading for flights and route edges
- Mongo seed support
- flight normalization support
- aircraft validation support
- seat seeding support
- repository base layer

### Confirmed incomplete or correction targets
- official entity coverage is incomplete
- current real implementation does not yet fully match the official project data model
- seat seeding / seat query flow is not fully operational in integrated testing
- sync runtime still needs real persistence integration over these entities
- passenger/ticket/reservation seeding still needs expansion/correction for the corrected large-scale model
- seed strategy must support both lightweight and fuller demo modes

---

## Module Boundaries

### This module may do
- define entities/models
- create DB engines/sessions/clients
- load datasets
- seed initial records
- normalize flights before operation
- validate aircraft route coherence
- provide repositories and persistence helpers
- persist distributed events/logs once integrated

### This module must not do
- expose public business routes
- compute Lamport/vector clocks
- resolve distributed conflicts
- decide ACK/REJECT semantics
- implement runtime replication policy
- reimplement business workflows already belonging to `backend_business`

---

## Source of Truth Role
`backend_data` is the persistence source of truth for the application.

Other modules must consume this layer rather than duplicating:
- SQLAlchemy engines
- Mongo clients
- model definitions
- raw DB access
- repository logic

This is especially important because project documentation already identified duplication and boundary violations as integration risks.

---

## Current Files

### `database.py`
Responsibility:
- central DB connectivity layer.

Provides:
- `get_session_factory()`
- `mongo_client()`
- `get_mongo_db()`
- cache/reset support if needed

Used by:
- `backend_business`
- later: `sync_runtime`

Important constraint:
- other modules should not create independent DB engines or Mongo clients outside this layer.

---

### `models.py`
Responsibility:
- define ORM/entity models.

Current documented implementation clearly includes at least:
- `Airport`
- `RouteEdge`
- `Flight`
- `Passenger`
- `Seat`
- `Reservation`
- `Ticket`
- `DistributedEvent`

### Important correction target
Official project model requires additional entities that are still missing or incomplete in current real implementation:
- `AircraftModel`
- `Aircraft`
- `DistributedNode`
- `SyncReplicaLog`
- `FlightStatusHistory`
- `RouteQueryResult`

Claude Code should treat model completion/alignment as a required correction.

---

### `csv_load.py`
Responsibility:
- load the official flights CSV and derive/load route-related information.

Current documented behavior includes:
- reading official practice flight dataset
- handling fields like `flight_date`, `flight_time`, `origin`, `destination`, `aircraft_id`
- optional legacy-format support
- constructing `RouteEdge` records from O-D pairs present in the dataset
- optional use of input matrices in `data/input/`

Important note:
- route/cost/time logic must remain easy to modify before demo day
- matrix-driven behavior should not be hardcoded into business logic

---

### `mongo_seed.py`
Responsibility:
- seed/load flight data and optional matrices into MongoDB (`NODE_3` side)

Current known real status:
- MongoDB has successfully been loaded with the official flights dataset in integrated validation
- Mongo is already part of real booted integrated environment

---

### `normalization.py`
Responsibility:
- normalize future flights to `SCHEDULED`

This is not optional:
- official project rules require future flights to be normalized to `SCHEDULED` before operation
- terminal/exception statuses must be respected appropriately

This logic should be explicit and testable, not just assumed in docs.

---

### `validation_aircraft.py`
Responsibility:
- validate aircraft operational coherence

Expected behavior:
- aircraft should not “magically” appear at impossible airports between routes
- route chain should be checked using logical aircraft continuity

This is an official project requirement and should remain part of the initialization/validation pipeline.

---

### `seat_seeding.py`
Responsibility:
- create seats for flights during seeding phase

Current note:
- number of flights affected is limited by `SEAT_SEED_MAX_FLIGHTS` from configuration

Important correction context:
- official dataset has 60,000 flights
- full seat materialization for all flights may generate very large volumes
- seed strategy should therefore support configurable scaling

Recommended operating model:
- keep official 60,000 flights
- control how many flights receive full seat/passenger/reservation/ticket seed
- allow scaling up on stronger machines

---

### `time_utils.py`
Responsibility:
- UTC epoch milliseconds helpers

This is important because official project rules require:
- UTC
- epoch milliseconds
- no mixed date formats between modules

---

### `repositories/`
Responsibility:
- repository primitives for persistence access

Current role:
- provide reusable persistence abstractions to be consumed by `backend_business`
- later support `sync_runtime` integration

Constraint:
- business layer should consume repositories/sessions from here instead of duplicating persistence logic.

---

## Official Dataset and Input Sources

### Official flights dataset
Current documented path:
- `data/02 - Practica 3 Dataset Flights.csv`

Used by:
- `scripts/data_load/load_postgres.py`
- `scripts/data_load/load_mongo.py`
- or unified loading flow depending on current branch integration

### Other official inputs
The system is also expected to use:
- economy cost matrix
- first class cost matrix
- time matrix

These should remain externally editable and easy to replace before demo day.

---

## Current Known Real Gaps

Claude Code should treat the following as active correction targets.

### 1. Data model is not fully aligned with official definition
Current real implementation is missing part of the official entity set.

This affects:
- aircraft modeling
- distributed node modeling
- sync replica logs
- flight status history
- route query persistence

### 2. Seats are not fully operational in practice
Integrated testing showed:
- seats route exists
- route responds correctly
- but returned empty seat data

This strongly suggests one or more problems in:
- seat seeding
- seat persistence
- seat-flight linkage
- seat query path

### 3. Passenger/ticket/reservation seed model needs expansion
Project corrections now require a more realistic data model:
- aircraft models and fleet
- international passengers (Unicode)
- seeded sold/reserved seat distributions
- better linkage between flights, seats, passengers, reservations, and tickets

### 4. Persistence layer must support real sync runtime
`sync_runtime` still needs this layer to provide real persistence for:
- `Seat`
- `DistributedEvent`
- `SyncReplicaLog`
- `Reservation`
- `Ticket`

Current runtime still has provisional in-memory parts that must move onto this persistence layer.

---

## Corrected Data Model Direction
The persistence layer should converge toward the official project model, including:

- `Airport`
- `RouteEdge`
- `AircraftModel`
- `Aircraft`
- `Flight`
- `Seat`
- `Passenger`
- `Reservation`
- `Ticket`
- `DistributedNode`
- `DistributedEvent`
- `SyncReplicaLog`
- `FlightStatusHistory`
- `RouteQueryResult`

### Important modeling idea
The corrected design should remain mostly normalized, but performance-sensitive aggregate fields may exist on `Flight`, such as:
- class capacities
- sold counts per class
- reserved counts per class
- available counts per class

Those fields should be treated as derived/cached counters, not as replacements for `Seat` truth.

---

## Seed Strategy Direction
Current and future corrections imply this seed pipeline should exist or be completed:

1. load airports/routes/matrices
2. load aircraft models
3. load aircraft fleet
4. load 60,000 flights
5. normalize future flights to `SCHEDULED`
6. validate aircraft coherence
7. seed/generate passengers
8. seed seats for configurable subset or full set of flights
9. assign initial seat states using configured percentages
10. create matching reservations/tickets where applicable

### Important scaling rule
The flights dataset should remain complete (60,000 flights), but high-volume derived records should remain configurable:
- seats
- passengers
- reservations
- tickets

This supports:
- lightweight demo mode
- larger full-data mode on stronger machines

---

## International Passenger Data Requirement
Project corrections now imply passenger data must support a global airline context.

That means:
- Unicode-safe passenger names
- non-Spanish/non-Latin character support
- no overly restrictive name validation based only on Latin letters
- persistence and APIs must not break with international names

Claude Code should assume UTF-8/Unicode-safe storage is required.

---

## Configuration Dependencies
This module depends on:

### `config/app_settings.py`
Used for:
- synthetic route costs if needed
- route-related defaults
- initial sold/reserved percentages
- seat seed limits
- other demo scaling parameters

### Environment variables
Defined through:
- `.env.example`
- runtime environment
- docs/configurables.md

---

## What Other Modules Should Import From Here

### `backend_business`
Should import:
- session factory
- repositories
- ORM models
- persistence helpers

Should not:
- duplicate engines
- duplicate model definitions
- bypass repositories/sessions with ad hoc persistence patterns

### `sync_runtime`
Should eventually consume:
- real seat reads/writes
- distributed event persistence
- replica log persistence
- reservation/ticket state updates

---

## Operational Expectations for Claude Code
If Claude Code edits this module, it should assume:

1. Persistence changes here affect the entire project.
2. Schema/model alignment is currently one of the highest-priority correction areas.
3. Any model addition should be done consistently with the official project entity definitions.
4. Seeding must remain configurable for machine capacity.
5. Runtime sync integration depends on this module becoming the real persistence backend for distributed operations.
6. The existing 60,000-flight load is valid, but the derived data model still needs correction and expansion.

---

## Quick Local Usage
Typical backend boot path after data loading:

```bash
cd apps/backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
Typical data loading path depends on current scripts in project, but documented loading already includes:

PostgreSQL load
MongoDB load
integrated load_all.py flow in some branches/docs
Recommended Related Docs
docs/configurables.md
docs/runbook.md
docs/data-model/entity-map.md
integrated backend + sync status documentation
official project architecture/data model/sync rules/API contracts docs
Short Summary

backend_data is already the active persistence/data-loading layer of the project and is successfully integrated into the bootable backend.

But it is not yet final.

Main pending work:

complete official entity coverage
fix operational seat data path
expand/correct seed strategy
add missing persistence support needed by sync runtime
prepare corrected large-scale data model for flights, seats, passengers, tickets, and distributed logs