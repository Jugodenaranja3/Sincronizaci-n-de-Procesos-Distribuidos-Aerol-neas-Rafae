from __future__ import annotations

from typing import Generic, List, Optional, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field


T = TypeVar("T")


class ResponseMeta(BaseModel):
    total: Optional[int] = None
    page: Optional[int] = None
    page_size: Optional[int] = Field(default=None, alias="pageSize")


class ErrorItem(BaseModel):
    code: str
    message: str


class ResponseEnvelope(BaseModel, Generic[T]):
    success: bool
    message: str
    data: Optional[T] = None
    meta: Optional[ResponseMeta] = None
    errors: List[ErrorItem] = Field(default_factory=list)


class FlightSummary(BaseModel):
    id: UUID
    flight_code: str = Field(alias="flightCode")
    origin_airport_code: str = Field(alias="originAirportCode")
    destination_airport_code: str = Field(alias="destinationAirportCode")
    scheduled_departure_utc_ms: int = Field(alias="scheduledDepartureUtcMs")
    status: str
    economy_price: Optional[float] = Field(default=None, alias="economyPrice")
    first_class_price: Optional[float] = Field(default=None, alias="firstClassPrice")
    is_direct: bool = Field(alias="isDirect")
    stopover_airports: Optional[str] = Field(default=None, alias="stopoverAirports")

    class Config:
        populate_by_name = True


class FlightDetail(FlightSummary):
    aircraft_id: Optional[UUID] = Field(default=None, alias="aircraftId")
    aircraft_registration: Optional[str] = Field(default=None, alias="aircraftRegistration")
    aircraft_fleet_id: Optional[str] = Field(default=None, alias="aircraftFleetId")
    economy_seats_total: Optional[int] = Field(default=None, alias="economySeatsTotal")
    first_class_seats_total: Optional[int] = Field(default=None, alias="firstClassSeatsTotal")
    economy_seats_available: Optional[int] = Field(default=None, alias="economySeatsAvailable")
    first_class_seats_available: Optional[int] = Field(default=None, alias="firstClassSeatsAvailable")
    economy_seats_sold: Optional[int] = Field(default=None, alias="economySeatsSold")
    first_class_seats_sold: Optional[int] = Field(default=None, alias="firstClassSeatsSold")
    economy_seats_reserved: Optional[int] = Field(default=None, alias="economySeatsReserved")
    first_class_seats_reserved: Optional[int] = Field(default=None, alias="firstClassSeatsReserved")
    economy_price: Optional[float] = Field(default=None, alias="economyPrice")
    first_class_price: Optional[float] = Field(default=None, alias="firstClassPrice")
    is_direct: bool = Field(alias="isDirect")
    stopover_airports: Optional[str] = Field(default=None, alias="stopoverAirports")

    class Config:
        populate_by_name = True


class AirportInfo(BaseModel):
    code: str
    city_name: str = Field(alias="cityName")
    country_code: str = Field(alias="countryCode")
    utc_offset_minutes: int = Field(alias="utcOffsetMinutes")
    is_active: bool = Field(alias="isActive")

    class Config:
        populate_by_name = True


class SeatInfo(BaseModel):
    id: UUID
    seat_number: str = Field(alias="seatNumber")
    seat_class: str = Field(alias="seatClass")
    seat_state: str = Field(alias="seatState")

    class Config:
        populate_by_name = True


class ReservationCreate(BaseModel):
    flight_id: UUID = Field(alias="flightId")
    seat_number: str = Field(alias="seatNumber")
    passport_number: str = Field(alias="passportNumber")
    full_name: str = Field(alias="fullName")
    email: Optional[str] = None
    # Entry-node context: where the purchase originates.
    # entryCity  — human-readable city name (e.g. "La Paz", "Kyiv", "Beijing")
    # entryNodeId — node identifier (NODE_1 / NODE_2 / NODE_3); if omitted the
    #               receiving node is assumed to be the entry node.
    entry_city: Optional[str] = Field(default=None, alias="entryCity")
    entry_node_id: Optional[str] = Field(default=None, alias="entryNodeId")

    class Config:
        populate_by_name = True


class ReservationInfo(BaseModel):
    id: UUID
    flight_id: UUID = Field(alias="flightId")
    seat_id: UUID = Field(alias="seatId")
    seat_number: str = Field(alias="seatNumber")
    reservation_status: str = Field(alias="reservationStatus")

    class Config:
        populate_by_name = True


class TicketPurchaseCreate(BaseModel):
    flight_id: UUID = Field(alias="flightId")
    seat_number: str = Field(alias="seatNumber")
    passport_number: str = Field(alias="passportNumber")
    full_name: str = Field(alias="fullName")
    email: Optional[str] = None
    # Entry-node context: where the purchase originates.
    # entryCity  — human-readable city name (e.g. "La Paz", "Kyiv", "Beijing")
    # entryNodeId — node identifier (NODE_1 / NODE_2 / NODE_3); if omitted the
    #               receiving node is assumed to be the entry node.
    entry_city: Optional[str] = Field(default=None, alias="entryCity")
    entry_node_id: Optional[str] = Field(default=None, alias="entryNodeId")

    class Config:
        populate_by_name = True


class TicketInfo(BaseModel):
    id: UUID
    ticket_number: str = Field(alias="ticketNumber")
    passenger_id: UUID = Field(alias="passengerId")
    flight_id: UUID = Field(alias="flightId")
    seat_id: UUID = Field(alias="seatId")
    ticket_status: str = Field(alias="ticketStatus")

    class Config:
        populate_by_name = True


class PassengerCreate(BaseModel):
    passport_number: str = Field(alias="passportNumber")
    full_name: str = Field(alias="fullName")
    email: Optional[str] = None

    class Config:
        populate_by_name = True


class PassengerInfo(BaseModel):
    id: UUID
    passport_number: str = Field(alias="passportNumber")
    full_name: str = Field(alias="fullName")
    email: Optional[str] = None

    class Config:
        populate_by_name = True


class RouteSegmentInfo(BaseModel):
    origin_airport_code: str = Field(alias="originAirportCode")
    destination_airport_code: str = Field(alias="destinationAirportCode")

    class Config:
        populate_by_name = True


class RouteVariantInfo(BaseModel):
    criterion: str
    total_cost: int = Field(alias="totalCost")
    total_first_class_cost: int = Field(alias="totalFirstClassCost")
    total_time_minutes: int = Field(alias="totalTimeMinutes")
    segments: List[RouteSegmentInfo]

    class Config:
        populate_by_name = True


class FlightGenerateRequest(BaseModel):
    origin: str
    destination: str
    departure_date: Optional[str] = Field(default=None, alias="departureDate")

    class Config:
        populate_by_name = True


class OptimalRoutesInfo(BaseModel):
    origin_airport_code: str = Field(alias="originAirportCode")
    destination_airport_code: str = Field(alias="destinationAirportCode")
    routes: List[RouteVariantInfo]

    class Config:
        populate_by_name = True


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardSummaryInfo(BaseModel):
    total_flights: int = Field(alias="totalFlights")
    flights_with_seats: int = Field(alias="flightsWithSeats")
    flights_without_seats: int = Field(alias="flightsWithoutSeats")
    total_seats: int = Field(alias="totalSeats")
    seats_available: int = Field(alias="seatsAvailable")
    seats_reserved: int = Field(alias="seatsReserved")
    seats_sold: int = Field(alias="seatsSold")
    seats_refund_pending: int = Field(alias="seatsRefundPending")
    seats_refunded_available: int = Field(alias="seatsRefundedAvailable")
    total_tickets: int = Field(alias="totalTickets")
    tickets_paid: int = Field(alias="ticketsPaid")
    tickets_refund_pending: int = Field(alias="ticketsRefundPending")
    tickets_refunded: int = Field(alias="ticketsRefunded")

    class Config:
        populate_by_name = True


class FlightDashboardInfo(BaseModel):
    id: UUID
    flight_code: str = Field(alias="flightCode")
    origin_airport_code: str = Field(alias="originAirportCode")
    destination_airport_code: str = Field(alias="destinationAirportCode")
    scheduled_departure_utc_ms: int = Field(alias="scheduledDepartureUtcMs")
    status: str
    economy_seats_total: Optional[int] = Field(default=None, alias="economySeatsTotal")
    first_class_seats_total: Optional[int] = Field(default=None, alias="firstClassSeatsTotal")
    economy_seats_available: Optional[int] = Field(default=None, alias="economySeatsAvailable")
    first_class_seats_available: Optional[int] = Field(default=None, alias="firstClassSeatsAvailable")
    economy_seats_sold: Optional[int] = Field(default=None, alias="economySeatsSold")
    first_class_seats_sold: Optional[int] = Field(default=None, alias="firstClassSeatsSold")
    economy_seats_reserved: Optional[int] = Field(default=None, alias="economySeatsReserved")
    first_class_seats_reserved: Optional[int] = Field(default=None, alias="firstClassSeatsReserved")

    class Config:
        populate_by_name = True


# ---------------------------------------------------------------------------
# Ticket receipt (comprobante)
# ---------------------------------------------------------------------------

class TicketReceiptInfo(BaseModel):
    ticket_id: UUID = Field(alias="ticketId")
    ticket_number: str = Field(alias="ticketNumber")
    ticket_status: str = Field(alias="ticketStatus")
    issued_at_utc_ms: Optional[int] = Field(default=None, alias="issuedAtUtcMs")
    price_paid: int = Field(alias="pricePaid")
    passenger_id: UUID = Field(alias="passengerId")
    passport_number: str = Field(alias="passportNumber")
    full_name: str = Field(alias="fullName")
    email: Optional[str] = None
    flight_id: Optional[UUID] = Field(default=None, alias="flightId")
    flight_code: Optional[str] = Field(default=None, alias="flightCode")
    origin_airport_code: Optional[str] = Field(default=None, alias="originAirportCode")
    destination_airport_code: Optional[str] = Field(default=None, alias="destinationAirportCode")
    scheduled_departure_utc_ms: Optional[int] = Field(default=None, alias="scheduledDepartureUtcMs")
    seat_number: Optional[str] = Field(default=None, alias="seatNumber")
    seat_class: Optional[str] = Field(default=None, alias="seatClass")
    seat_state: Optional[str] = Field(default=None, alias="seatState")

    class Config:
        populate_by_name = True


# ---------------------------------------------------------------------------
# Dashboard analytics / fleet / sync metrics
# ---------------------------------------------------------------------------


class EntryCityAnalyticsItem(BaseModel):
    entry_city: str = Field(alias="entryCity")
    total_operations: int = Field(alias="totalOperations")

    class Config:
        populate_by_name = True


class FleetAircraftInfo(BaseModel):
    aircraft_id: UUID = Field(alias="aircraftId")
    registration: str
    fleet_id: Optional[str] = Field(default=None, alias="fleetId")
    model_code: Optional[str] = Field(default=None, alias="modelCode")
    model_name: Optional[str] = Field(default=None, alias="modelName")
    economy_seat_count: Optional[int] = Field(default=None, alias="economySeatCount")
    first_class_seat_count: Optional[int] = Field(default=None, alias="firstClassSeatCount")
    active_flights: int = Field(alias="activeFlights")

    class Config:
        populate_by_name = True


class SyncMetricsInfo(BaseModel):
    total_events: int = Field(alias="totalEvents")
    conflict_events: int = Field(alias="conflictEvents")
    last_event_physical_timestamp_ms: Optional[int] = Field(
        default=None, alias="lastEventPhysicalTimestampMs"
    )

    class Config:
        populate_by_name = True

