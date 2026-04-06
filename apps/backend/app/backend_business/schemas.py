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

    class Config:
        populate_by_name = True


class FlightDetail(FlightSummary):
    aircraft_registration: Optional[str] = Field(default=None, alias="aircraftRegistration")
    aircraft_fleet_id: Optional[str] = Field(default=None, alias="aircraftFleetId")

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
    total_time_minutes: int = Field(alias="totalTimeMinutes")
    segments: List[RouteSegmentInfo]

    class Config:
        populate_by_name = True


class OptimalRoutesInfo(BaseModel):
    origin_airport_code: str = Field(alias="originAirportCode")
    destination_airport_code: str = Field(alias="destinationAirportCode")
    routes: List[RouteVariantInfo]

    class Config:
        populate_by_name = True
