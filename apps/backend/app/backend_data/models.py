"""Modelos SQLAlchemy alineados al modelo oficial (entidades core)."""

from __future__ import annotations

import uuid
from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class Airport(Base):
    __tablename__ = "airports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False, index=True)
    city_name: Mapped[str] = mapped_column(String(128), nullable=False)
    country_code: Mapped[str] = mapped_column(String(4), nullable=False)
    utc_offset_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RouteEdge(Base):
    __tablename__ = "route_edges"
    __table_args__ = (UniqueConstraint("origin_airport_code", "destination_airport_code"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    origin_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    destination_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    economy_base_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    first_class_base_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Flight(Base):
    __tablename__ = "flights"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    scheduled_departure_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    origin_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    destination_airport_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SCHEDULED")
    aircraft_registration: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    aircraft_fleet_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)

    seats: Mapped[list[Seat]] = relationship(back_populates="flight", cascade="all, delete-orphan")


class Passenger(Base):
    __tablename__ = "passengers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    passport_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(256), nullable=False)
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)


class Seat(Base):
    __tablename__ = "seats"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("flights.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seat_number: Mapped[str] = mapped_column(String(8), nullable=False)
    seat_class: Mapped[str] = mapped_column(String(32), nullable=False)
    seat_state: Mapped[str] = mapped_column(String(32), nullable=False, default="AVAILABLE")
    current_passenger_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("passengers.id", ondelete="SET NULL"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    flight: Mapped[Flight] = relationship(back_populates="seats")

    __table_args__ = (UniqueConstraint("flight_id", "seat_number"),)


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    flight_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("flights.id"), nullable=False)
    seat_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("seats.id"), nullable=False)
    passenger_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("passengers.id"), nullable=False)
    reservation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_at_utc_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    vector_clock_snapshot: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    ticket_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    passenger_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("passengers.id"), nullable=False)
    ticket_status: Mapped[str] = mapped_column(String(32), nullable=False)
    price_paid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    flight_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("flights.id"), nullable=True)
    seat_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("seats.id"), nullable=True)


class DistributedEvent(Base):
    __tablename__ = "distributed_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    origin_node_id: Mapped[str] = mapped_column(String(16), nullable=False)
    lamport_time: Mapped[int] = mapped_column(BigInteger, nullable=False)
    vector_clock: Mapped[dict | list] = mapped_column(JSONB, nullable=False)
    payload_json: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    created_at_utc_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
