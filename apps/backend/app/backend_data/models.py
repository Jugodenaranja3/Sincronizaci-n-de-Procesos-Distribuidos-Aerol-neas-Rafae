"""
SQLAlchemy ORM models for the distributed airline reservation system.

Node topology:
  NODE_1 -> PostgreSQL (arp_node1, port 5432)
  NODE_2 -> PostgreSQL (arp_node2, port 5433)
  NODE_3 -> MongoDB    (arp_node3, port 27017)  -- managed separately in mongo_seed.py

Design rules applied here:
  - All PKs are UUID4.
  - Timestamps are UTC epoch milliseconds (BigInteger).
  - IDs crossing module/API boundaries are stored as str in transit.
  - Flight.aircraft_id is a proper nullable FK to aircraft.id (primary relation path).
  - Flight.aircraft_registration / aircraft_fleet_id remain as secondary soft string fields
    for CSV compatibility and legacy display — they carry no FK constraint.
  - DistributedEvent context refs (flight_id, seat_id, etc.) are String, not FK,
    so events can be persisted before their related entities exist locally.
  - Derived seat counters on Flight are nullable caches; the Seat table is truth.
  - DistributedEvent columns are kept in sync with sync_logic.DistributedEvent dataclass.
"""

from __future__ import annotations

import uuid
from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


# ---------------------------------------------------------------------------
# REFERENCE / INFRASTRUCTURE TABLES
# ---------------------------------------------------------------------------


class Airport(Base):
    """IATA airport registry. Populated from O-D pairs in the CSV dataset."""

    __tablename__ = "airports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False, index=True)
    city_name: Mapped[str] = mapped_column(String(128), nullable=False)
    country_code: Mapped[str] = mapped_column(String(4), nullable=False)
    utc_offset_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RouteEdge(Base):
    """
    Directed route edge between two airports.
    Costs/times come from the matrix CSVs or SYNTHETIC_ROUTE_* defaults.
    One edge per ordered (origin, destination) pair — not necessarily bidirectional.
    """

    __tablename__ = "route_edges"
    __table_args__ = (UniqueConstraint("origin_airport_code", "destination_airport_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    origin_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    destination_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    economy_base_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    first_class_base_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AircraftModel(Base):
    """
    Aircraft type / model registry (e.g. Boeing 737-800, Airbus A380).
    Not loaded from the practice CSV — populated separately if needed.
    """

    __tablename__ = "aircraft_models"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    manufacturer: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    economy_seat_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_class_seat_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    aircraft: Mapped[list[Aircraft]] = relationship(back_populates="model")


class Aircraft(Base):
    """
    Physical aircraft in the fleet.
    `registration` is the natural key used in Flight.aircraft_registration (soft link, no FK).
    `fleet_id` maps to aircraft_id in the practice CSV.
    """

    __tablename__ = "aircraft"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    registration: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    fleet_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    aircraft_model_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("aircraft_models.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    model: Mapped[AircraftModel | None] = relationship(back_populates="aircraft")
    flights: Mapped[list["Flight"]] = relationship(back_populates="aircraft")


class DistributedNode(Base):
    """
    Registry of the 3 distributed nodes.
    Populated once at startup; provides queryable topology metadata.
    node_id must be one of: NODE_1, NODE_2, NODE_3.
    """

    __tablename__ = "distributed_nodes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    node_id: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    db_engine: Mapped[str] = mapped_column(String(32), nullable=False)  # postgresql | mongodb
    host: Mapped[str | None] = mapped_column(String(256), nullable=True)
    port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Full internal API base URL consumed by NodeHttpClient._resolve_base_url()
    # e.g. "http://127.0.0.1:8001"  (mirrors NODE_1_BASE_URL / NODE_2_BASE_URL / NODE_3_BASE_URL)
    api_base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    last_seen_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


# ---------------------------------------------------------------------------
# CORE OPERATIONAL TABLES
# ---------------------------------------------------------------------------


class Flight(Base):
    """
    Scheduled flight.

    `aircraft_registration` and `aircraft_fleet_id` are soft references to
    Aircraft.registration / Aircraft.fleet_id — no FK constraint so CSV load
    never blocks on missing fleet pre-population.

    The economy_seats_* / first_class_seats_* columns are derived counters
    (cached aggregates) updated by the seat-seeding and seat-state-change flows.
    The Seat table is the authoritative source of truth for individual seat state.
    """

    __tablename__ = "flights"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    scheduled_departure_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    actual_departure_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    origin_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    destination_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SCHEDULED")
    # Primary aircraft relation — proper FK, nullable so CSV load works before fleet is pre-populated
    aircraft_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("aircraft.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Secondary / legacy display fields — preserved for CSV compatibility and display purposes
    # When aircraft_id is set these become redundant but are kept for convenience/legacy reads
    aircraft_registration: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    aircraft_fleet_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    # Derived seat counters (nullable = not yet computed; updated by seed and seat-state flows)
    economy_seats_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_class_seats_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    economy_seats_available: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_class_seats_available: Mapped[int | None] = mapped_column(Integer, nullable=True)
    economy_seats_sold: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_class_seats_sold: Mapped[int | None] = mapped_column(Integer, nullable=True)
    economy_seats_reserved: Mapped[int | None] = mapped_column(Integer, nullable=True)
    first_class_seats_reserved: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Prices in USD
    economy_price: Mapped[float | None] = mapped_column(Integer, nullable=True)
    first_class_price: Mapped[float | None] = mapped_column(Integer, nullable=True)

    # Route information
    is_direct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    stopover_airports: Mapped[str | None] = mapped_column(String(256), nullable=True)  # JSON array of airport codes

    aircraft: Mapped["Aircraft | None"] = relationship(back_populates="flights")
    seats: Mapped[list["Seat"]] = relationship(back_populates="flight", cascade="all, delete-orphan")
    status_history: Mapped[list["FlightStatusHistory"]] = relationship(
        back_populates="flight", cascade="all, delete-orphan"
    )


class Passenger(Base):
    """Passenger profile. Unicode-safe (String(256)) for international names."""

    __tablename__ = "passengers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    passport_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(256), nullable=False)
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)


class Seat(Base):
    """
    Individual seat on a flight.

    `seat_state` valid values (from sync_runtime.constants):
      AVAILABLE, RESERVED, SOLD, CANCELLED_RESERVATION,
      REFUND_PENDING, REFUNDED_AVAILABLE

    `version` is an optimistic-lock counter incremented on every state change.

    `last_state_changed_at_utc_ms` / `last_state_changed_by_node_id` support
    the SeatStateResponse contract in sync_runtime.internal_models.
    """

    __tablename__ = "seats"
    __table_args__ = (UniqueConstraint("flight_id", "seat_number"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flights.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seat_number: Mapped[str] = mapped_column(String(8), nullable=False)
    seat_class: Mapped[str] = mapped_column(String(32), nullable=False)  # ECONOMY | FIRST
    seat_state: Mapped[str] = mapped_column(String(32), nullable=False, default="AVAILABLE")
    current_passenger_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("passengers.id", ondelete="SET NULL"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Audit fields required by SeatStateResponse (sync_runtime.internal_models)
    last_state_changed_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_state_changed_by_node_id: Mapped[str | None] = mapped_column(String(16), nullable=True)

    flight: Mapped[Flight] = relationship(back_populates="seats")


class Reservation(Base):
    """
    Seat reservation.
    Status lifecycle: ACTIVE -> CANCELLED | (converted to SOLD via ticket purchase)
    """

    __tablename__ = "reservations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flights.id"), nullable=False, index=True
    )
    seat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seats.id"), nullable=False, index=True
    )
    passenger_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("passengers.id"), nullable=False, index=True
    )
    reservation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    updated_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    vector_clock_snapshot: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)


class Ticket(Base):
    """
    Purchased ticket.
    Status lifecycle: PAID -> REFUND_PENDING -> REFUNDED
    Two-step refund: request sets REFUND_PENDING (fast replication),
    confirm sets REFUNDED (eventual propagation, default 15 min delay).
    """

    __tablename__ = "tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    ticket_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    passenger_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("passengers.id"), nullable=False, index=True
    )
    flight_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flights.id"), nullable=True, index=True
    )
    seat_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seats.id"), nullable=True, index=True
    )
    ticket_status: Mapped[str] = mapped_column(String(32), nullable=False)
    price_paid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    issued_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    vector_clock_snapshot: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)


# ---------------------------------------------------------------------------
# FLIGHT STATUS HISTORY
# ---------------------------------------------------------------------------


class FlightStatusHistory(Base):
    """
    Immutable audit log of every flight status change.
    One row per transition; distributed_event_id is a soft ref (string, no FK).
    """

    __tablename__ = "flight_status_history"
    __table_args__ = (
        Index("ix_fsh_flight_changed", "flight_id", "changed_at_utc_ms"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flights.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status_before: Mapped[str] = mapped_column(String(32), nullable=False)
    status_after: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_by_node_id: Mapped[str] = mapped_column(String(16), nullable=False)
    changed_at_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # Distributed metadata — required for sync-aware status history queries
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    vector_clock: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    physical_timestamp_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    # Soft reference to the distributed event that triggered the change (may be empty string)
    distributed_event_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    flight: Mapped["Flight"] = relationship(back_populates="status_history")


# ---------------------------------------------------------------------------
# DISTRIBUTED SYNC TABLES
# ---------------------------------------------------------------------------


class DistributedEvent(Base):
    """
    Persistent record of every distributed event created or received by this node.

    Column alignment with sync_logic.DistributedEvent dataclass:
      ORM column                  <-> dataclass field
      event_type                  <-> eventType
      entity_type                 <-> entityType
      entity_id                   <-> entityId
      flight_id                   <-> flightId
      seat_id                     <-> seatId
      reservation_id              <-> reservationId
      ticket_id                   <-> ticketId
      passenger_id                <-> passengerId
      origin_node_id              <-> originNodeId
      target_node_id              <-> targetNodeId
      lamport_time                <-> lamportTime
      vector_clock                <-> vectorClock
      physical_timestamp_ms       <-> physicalTimestamp
      payload_json                <-> payloadJson
      event_status                <-> eventStatus
      conflict_flag               <-> conflictFlag
      conflict_resolution_note    <-> conflictResolutionNote
      created_at_utc_ms           DB insert timestamp (not in dataclass)
    """

    __tablename__ = "distributed_events"
    __table_args__ = (
        Index("ix_de_origin_type", "origin_node_id", "event_type"),
        Index("ix_de_flight_seat", "flight_id", "seat_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # Context references (strings, not FKs — events can be received before local entities exist)
    flight_id: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    seat_id: Mapped[str] = mapped_column(String(64), nullable=False, default="", index=True)
    reservation_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    ticket_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    passenger_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    # Node routing
    origin_node_id: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    target_node_id: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    # Logical clocks
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False)
    vector_clock: Mapped[dict | list] = mapped_column(JSONB, nullable=False)
    physical_timestamp_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    # Payload and status
    payload_json: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    event_status: Mapped[str] = mapped_column(String(32), nullable=False, default="CREATED")
    conflict_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    conflict_resolution_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # DB-level insert timestamp (separate from physicalTimestamp which is the event's logical time)
    created_at_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)


class SyncReplicaLog(Base):
    """
    Persistent replication log entry.

    One row per (event, target_node) replication attempt.
    `distributed_event_id` is a string soft-reference so logs can be written
    before the full DistributedEvent row is committed.

    status valid values (from sync_runtime.constants):
      PENDING, SENT, RECEIVED, APPLIED, FAILED, RETRYING
    """

    __tablename__ = "sync_replica_logs"
    __table_args__ = (
        Index("ix_srl_event_target", "distributed_event_id", "target_node_id"),
        Index("ix_srl_source_status", "source_node_id", "replication_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    # Soft ref — not FK, so the log can exist even if event row hasn't been flushed yet
    distributed_event_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_node_id: Mapped[str] = mapped_column(String(16), nullable=False)
    target_node_id: Mapped[str] = mapped_column(String(16), nullable=False)
    replication_status: Mapped[str] = mapped_column(String(32), nullable=False)
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False)
    vector_clock: Mapped[dict | list] = mapped_column(JSONB, nullable=False)
    sent_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    received_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    applied_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


# ---------------------------------------------------------------------------
# ROUTE QUERY PERSISTENCE
# ---------------------------------------------------------------------------


class RouteQueryResult(Base):
    """
    Cached result of a route computation (Dijkstra / TSP).
    Allows dashboards and repeated queries to avoid re-computation.
    `path_json` stores the ordered list of airport codes as a JSON array.
    """

    __tablename__ = "route_query_results"
    __table_args__ = (
        Index("ix_rqr_origin_dest_criterion", "origin_airport_code", "destination_airport_code", "criterion"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    origin_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    destination_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    criterion: Mapped[str] = mapped_column(String(32), nullable=False)  # LOWEST_COST | LOWEST_TIME
    path_json: Mapped[list] = mapped_column(JSONB, nullable=False)  # ["ATL", "MIA", "LON"]
    total_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    total_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    computed_at_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    requested_by_node_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
