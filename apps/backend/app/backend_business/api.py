"""Routers públicos de negocio (Persona 2)."""

from __future__ import annotations

from typing import List
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.backend_business.schemas import (
    ErrorItem,
    FlightDetail,
    FlightSummary,
    OptimalRoutesInfo,
    PassengerCreate,
    PassengerInfo,
    ReservationCreate,
    ReservationInfo,
    ResponseEnvelope,
    ResponseMeta,
    RouteSegmentInfo,
    RouteVariantInfo,
    SeatInfo,
    TicketInfo,
    TicketPurchaseCreate,
)
from app.backend_business.services import FlightService, RouteService
from app.backend_data.database import get_session_factory
from app.backend_data.models import Flight, Passenger, Reservation, Seat, Ticket
from app.backend_data.time_utils import utc_now_ms
from config.app_settings import API_V1_PREFIX, ROUTE_PRIMARY_CRITERION, ROUTE_SECONDARY_CRITERION


router = APIRouter(prefix=API_V1_PREFIX, tags=["api-v1"])


def get_db_session() -> Session:
    """Dependencia FastAPI para obtener una sesión SQLAlchemy."""
    factory = get_session_factory()
    if factory is None:
        raise HTTPException(status_code=500, detail="PostgreSQL no está configurado")
    session = factory()
    try:
        yield session
    finally:
        session.close()


@router.get("/ping", response_model=ResponseEnvelope[dict])
def api_ping() -> ResponseEnvelope[dict]:
    return ResponseEnvelope(success=True, message="pong", data={"ok": True})


@router.get(
    "/flights/search",
    response_model=ResponseEnvelope[List[FlightSummary]],
)
def search_flights(
    origin: str | None = Query(default=None, description="Código IATA de aeropuerto origen"),
    destination: str | None = Query(default=None, description="Código IATA de aeropuerto destino"),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[list[FlightSummary]]:
    """Búsqueda simple de vuelos por origen/destino.

    Para la práctica se filtra únicamente por códigos de aeropuerto y se limita
    el número de resultados para evitar respuestas enormes.
    """

    service = FlightService(session)
    flights = service.search_flights(origin=origin, destination=destination, limit=limit)

    items: list[FlightSummary] = [
        FlightSummary(
            id=f.id,
            flightCode=f.flight_code,
            originAirportCode=f.origin_airport_code,
            destinationAirportCode=f.destination_airport_code,
            scheduledDepartureUtcMs=f.scheduled_departure_utc_ms,
            status=f.status,
        )
        for f in flights
    ]

    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Flights found", data=items, meta=meta)


@router.get(
    "/flights/{flight_id}",
    response_model=ResponseEnvelope[FlightDetail],
)
def get_flight_detail(
    flight_id: UUID,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[FlightDetail]:
    """Detalle de un vuelo por ID (UUID)."""

    service = FlightService(session)
    flight = service.get_flight(flight_id)
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")

    detail = FlightDetail(
        id=flight.id,
        flightCode=flight.flight_code,
        originAirportCode=flight.origin_airport_code,
        destinationAirportCode=flight.destination_airport_code,
        scheduledDepartureUtcMs=flight.scheduled_departure_utc_ms,
        status=flight.status,
        aircraftRegistration=flight.aircraft_registration,
        aircraftFleetId=flight.aircraft_fleet_id,
    )

    return ResponseEnvelope(success=True, message="Flight detail", data=detail)


@router.get(
    "/flights/{flight_id}/seats",
    response_model=ResponseEnvelope[list[SeatInfo]],
)
def get_flight_seats(
    flight_id: UUID,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[list[SeatInfo]]:
    """Mapa de asientos de un vuelo.

    Devuelve la lista plana de asientos con número, clase y estado actual.
    """

    service = FlightService(session)
    # Verificar que el vuelo exista (y devolver 404 si no)
    flight = service.get_flight(flight_id)
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")

    seats = service.list_seats_for_flight(flight_id)
    items: list[SeatInfo] = [
        SeatInfo(
            id=s.id,
            seatNumber=s.seat_number,
            seatClass=s.seat_class,
            seatState=s.seat_state,
        )
        for s in seats
    ]

    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Flight seats", data=items, meta=meta)


@router.get(
    "/routes/optimal",
    response_model=ResponseEnvelope[OptimalRoutesInfo],
)
def get_optimal_routes(
    origin: str = Query(..., description="Código IATA de aeropuerto origen"),
    destination: str = Query(..., description="Código IATA de aeropuerto destino"),
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[OptimalRoutesInfo]:
    """Calcular rutas óptimas entre dos aeropuertos.

    Usa Dijkstra sobre la tabla RouteEdge y devuelve dos variantes
    cuando sea posible: por menor costo y por menor tiempo.
    """

    service = RouteService(session)
    result = service.compute_optimal_routes(origin, destination)
    if result is None:
        return ResponseEnvelope(
            success=False,
            message="No route found",
            errors=[
                ErrorItem(
                    code="ROUTE_NOT_FOUND",
                    message="No route exists between the given airports.",
                )
            ],
        )

    path_cost, path_time, by_pair = result

    def build_variant(path: List[str], criterion: str) -> RouteVariantInfo:
        segments: List[RouteSegmentInfo] = []
        total_cost = 0
        total_time = 0
        for i in range(len(path) - 1):
            o = path[i]
            d = path[i + 1]
            edge = by_pair.get((o, d))
            if edge is None:
                continue
            segments.append(
                RouteSegmentInfo(
                    originAirportCode=o,
                    destinationAirportCode=d,
                )
            )
            total_cost += int(edge.economy_base_cost)
            total_time += int(edge.duration_minutes or 0)
        return RouteVariantInfo(
            criterion=criterion,
            totalCost=total_cost,
            totalTimeMinutes=total_time,
            segments=segments,
        )

    variants: List[RouteVariantInfo] = []
    if path_cost:
        variants.append(build_variant(path_cost, ROUTE_PRIMARY_CRITERION))
    if path_time and path_time != path_cost:
        variants.append(build_variant(path_time, ROUTE_SECONDARY_CRITERION))

    info = OptimalRoutesInfo(
        originAirportCode=origin.strip().upper(),
        destinationAirportCode=destination.strip().upper(),
        routes=variants,
    )

    return ResponseEnvelope(success=True, message="Optimal routes computed", data=info)


@router.post(
    "/reservations",
    response_model=ResponseEnvelope[ReservationInfo],
)
def create_reservation(
    payload: ReservationCreate,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[ReservationInfo]:
    """Crear una reserva de asiento.

    Reglas básicas:
    - El vuelo debe existir.
    - El asiento debe existir para ese vuelo.
    - El asiento debe estar en estado AVAILABLE.
    - Si el pasajero no existe, se crea por pasaporte.
    """

    # Verificar vuelo
    flight: Flight | None = session.get(Flight, payload.flight_id)
    if not flight:
        return ResponseEnvelope(
            success=False,
            message="Flight not found",
            errors=[ErrorItem(code="FLIGHT_NOT_FOUND", message="Flight does not exist")],
        )

    # Buscar asiento dentro del vuelo
    stmt: Select[tuple[Seat]] = select(Seat).where(
        Seat.flight_id == payload.flight_id, Seat.seat_number == payload.seat_number
    )
    seat: Seat | None = session.scalars(stmt).first()
    if not seat:
        return ResponseEnvelope(
            success=False,
            message="Seat not found",
            errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat does not exist for this flight")],
        )

    if seat.seat_state != "AVAILABLE":
        return ResponseEnvelope(
            success=False,
            message="Seat not available",
            errors=[
                ErrorItem(
                    code="SEAT_NOT_AVAILABLE",
                    message=f"Seat {seat.seat_number} is not AVAILABLE (current state: {seat.seat_state})",
                )
            ],
        )

    # Obtener o crear pasajero por pasaporte
    p_stmt: Select[tuple[Passenger]] = select(Passenger).where(
        Passenger.passport_number == payload.passport_number
    )
    passenger: Passenger | None = session.scalars(p_stmt).first()
    if not passenger:
        passenger = Passenger(
            id=uuid4(),
            passport_number=payload.passport_number,
            full_name=payload.full_name,
            email=payload.email,
        )
        session.add(passenger)

    # Verificar que no exista ya una reserva activa para ese asiento
    r_stmt: Select[tuple[Reservation]] = select(Reservation).where(Reservation.seat_id == seat.id)
    existing_res: Reservation | None = session.scalars(r_stmt).first()
    if existing_res:
        return ResponseEnvelope(
            success=False,
            message="Seat already reserved",
            errors=[
                ErrorItem(
                    code="RESERVATION_EXISTS",
                    message="There is already a reservation for this seat.",
                )
            ],
        )

    now_ms = utc_now_ms()
    reservation = Reservation(
        id=uuid4(),
        flight_id=flight.id,
        seat_id=seat.id,
        passenger_id=passenger.id,
        reservation_status="ACTIVE",
        expires_at_utc_ms=None,
        lamport_time=0,
        vector_clock_snapshot=None,
    )

    # Marcar asiento como reservado
    seat.seat_state = "RESERVED"

    session.add(reservation)
    session.commit()

    info = ReservationInfo(
        id=reservation.id,
        flightId=reservation.flight_id,
        seatId=reservation.seat_id,
        seatNumber=seat.seat_number,
        reservationStatus=reservation.reservation_status,
    )

    return ResponseEnvelope(success=True, message="Seat reserved", data=info)


@router.post(
    "/reservations/{reservation_id}/cancel",
    response_model=ResponseEnvelope[ReservationInfo],
)
def cancel_reservation(
    reservation_id: UUID,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[ReservationInfo]:
    """Cancelar una reserva de asiento.

    Reglas básicas:
    - La reserva debe existir.
    - Si ya existe un ticket PAID para ese asiento/pasajero, no se puede cancelar.
    - Si el asiento está SOLD, tampoco se libera (flujo de refund va por otro endpoint).
    - Si todo es válido, la reserva pasa a CANCELLED y el asiento vuelve a AVAILABLE.
    """

    reservation: Reservation | None = session.get(Reservation, reservation_id)
    if not reservation:
        return ResponseEnvelope(
            success=False,
            message="Reservation not found",
            errors=[
                ErrorItem(
                    code="RESERVATION_NOT_FOUND",
                    message="Reservation does not exist",
                )
            ],
        )

    # Obtener asiento asociado
    seat: Seat | None = session.get(Seat, reservation.seat_id)
    if not seat:
        return ResponseEnvelope(
            success=False,
            message="Seat not found for reservation",
            errors=[
                ErrorItem(
                    code="SEAT_NOT_FOUND",
                    message="Seat associated to reservation does not exist",
                )
            ],
        )

    # Verificar si ya hay un ticket PAID para ese asiento y pasajero
    t_stmt: Select[tuple[Ticket]] = select(Ticket).where(
        Ticket.seat_id == seat.id,
        Ticket.passenger_id == reservation.passenger_id,
        Ticket.ticket_status == "PAID",
    )
    paid_ticket: Ticket | None = session.scalars(t_stmt).first()
    if paid_ticket is not None:
        return ResponseEnvelope(
            success=False,
            message="Reservation already purchased",
            errors=[
                ErrorItem(
                    code="RESERVATION_ALREADY_PURCHASED",
                    message="Cannot cancel a reservation with a PAID ticket. Use refund flow.",
                )
            ],
        )

    # Si el asiento está SOLD (sin ticket PAID, situación anómala), no liberar.
    if seat.seat_state == "SOLD":
        return ResponseEnvelope(
            success=False,
            message="Seat already sold",
            errors=[
                ErrorItem(
                    code="SEAT_SOLD",
                    message="Cannot cancel reservation because seat is SOLD.",
                )
            ],
        )

    # Actualizar reserva y asiento
    reservation.reservation_status = "CANCELLED"
    seat.seat_state = "AVAILABLE"

    session.commit()

    info = ReservationInfo(
        id=reservation.id,
        flightId=reservation.flight_id,
        seatId=reservation.seat_id,
        seatNumber=seat.seat_number,
        reservationStatus=reservation.reservation_status,
    )

    return ResponseEnvelope(success=True, message="Reservation cancelled", data=info)


@router.get(
    "/passengers/by-passport",
    response_model=ResponseEnvelope[PassengerInfo],
)
def get_passenger_by_passport(
    passport_number: str = Query(..., alias="passportNumber"),
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[PassengerInfo]:
    """Buscar pasajero por número de pasaporte."""

    stmt: Select[tuple[Passenger]] = select(Passenger).where(Passenger.passport_number == passport_number)
    passenger: Passenger | None = session.scalars(stmt).first()

    if not passenger:
        return ResponseEnvelope(
            success=False,
            message="Passenger not found",
            errors=[ErrorItem(code="PASSENGER_NOT_FOUND", message="Passenger does not exist")],
        )

    info = PassengerInfo(
        id=passenger.id,
        passportNumber=passenger.passport_number,
        fullName=passenger.full_name,
        email=passenger.email,
    )

    return ResponseEnvelope(success=True, message="Passenger found", data=info)


@router.post(
    "/passengers",
    response_model=ResponseEnvelope[PassengerInfo],
)
def create_or_get_passenger(
    payload: PassengerCreate,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[PassengerInfo]:
    """Alta idempotente de pasajero por pasaporte.

    Si el pasajero ya existe (mismo passportNumber), se devuelve el existente.
    """

    stmt: Select[tuple[Passenger]] = select(Passenger).where(
        Passenger.passport_number == payload.passport_number
    )
    passenger: Passenger | None = session.scalars(stmt).first()

    if passenger is None:
        passenger = Passenger(
            id=uuid4(),
            passport_number=payload.passport_number,
            full_name=payload.full_name,
            email=payload.email,
        )
        session.add(passenger)
        session.commit()
        created = True
    else:
        created = False

    info = PassengerInfo(
        id=passenger.id,
        passportNumber=passenger.passport_number,
        fullName=passenger.full_name,
        email=passenger.email,
    )

    msg = "Passenger created" if created else "Passenger already exists"
    return ResponseEnvelope(success=True, message=msg, data=info)


@router.get(
    "/flights/{flight_id}/passengers",
    response_model=ResponseEnvelope[list[PassengerInfo]],
)
def list_passengers_for_flight(
    flight_id: UUID,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[list[PassengerInfo]]:
    """Listar pasajeros asociados a un vuelo.

    Incluye pasajeros con reservas o tickets para ese vuelo (conjunto unión).
    """

    # Verificar que el vuelo exista
    flight: Flight | None = session.get(Flight, flight_id)
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")

    # Pasajeros con reservas
    r_stmt: Select[tuple[Passenger]] = (
        select(Passenger)
        .join(Reservation, Reservation.passenger_id == Passenger.id)
        .where(Reservation.flight_id == flight_id)
    )
    passengers_from_res = list(session.scalars(r_stmt).all())

    # Pasajeros con tickets
    t_stmt: Select[tuple[Passenger]] = (
        select(Passenger)
        .join(Ticket, Ticket.passenger_id == Passenger.id)
        .where(Ticket.flight_id == flight_id)
    )
    passengers_from_tickets = list(session.scalars(t_stmt).all())

    # Unir por id
    by_id: dict[UUID, Passenger] = {}
    for p in passengers_from_res + passengers_from_tickets:
        by_id[p.id] = p

    items: list[PassengerInfo] = [
        PassengerInfo(
            id=p.id,
            passportNumber=p.passport_number,
            fullName=p.full_name,
            email=p.email,
        )
        for p in by_id.values()
    ]

    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Flight passengers", data=items, meta=meta)


@router.post(
    "/tickets/purchase",
    response_model=ResponseEnvelope[TicketInfo],
)
def purchase_ticket(
    payload: TicketPurchaseCreate,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[TicketInfo]:
    """Comprar un asiento.

    Reglas básicas:
    - El vuelo y el asiento deben existir.
    - No se puede comprar un asiento en estado SOLD.
    - Si el asiento está RESERVED por otro pasajero, se rechaza.
    - Si está AVAILABLE o RESERVED por el mismo pasajero, se genera un ticket PAID
      y el asiento pasa a SOLD.
    """

    # Verificar vuelo
    flight: Flight | None = session.get(Flight, payload.flight_id)
    if not flight:
        return ResponseEnvelope(
            success=False,
            message="Flight not found",
            errors=[ErrorItem(code="FLIGHT_NOT_FOUND", message="Flight does not exist")],
        )

    # Buscar asiento
    stmt_seat: Select[tuple[Seat]] = select(Seat).where(
        Seat.flight_id == payload.flight_id, Seat.seat_number == payload.seat_number
    )
    seat: Seat | None = session.scalars(stmt_seat).first()
    if not seat:
        return ResponseEnvelope(
            success=False,
            message="Seat not found",
            errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat does not exist for this flight")],
        )

    if seat.seat_state == "SOLD":
        return ResponseEnvelope(
            success=False,
            message="Seat already sold",
            errors=[
                ErrorItem(
                    code="SEAT_SOLD",
                    message=f"Seat {seat.seat_number} is already SOLD.",
                )
            ],
        )

    # Obtener o crear pasajero
    p_stmt: Select[tuple[Passenger]] = select(Passenger).where(
        Passenger.passport_number == payload.passport_number
    )
    passenger: Passenger | None = session.scalars(p_stmt).first()
    if not passenger:
        passenger = Passenger(
            id=uuid4(),
            passport_number=payload.passport_number,
            full_name=payload.full_name,
            email=payload.email,
        )
        session.add(passenger)

    # Comprobar si hay reserva existente para ese asiento
    r_stmt: Select[tuple[Reservation]] = select(Reservation).where(Reservation.seat_id == seat.id)
    reservation: Reservation | None = session.scalars(r_stmt).first()
    if reservation and reservation.passenger_id != passenger.id:
        return ResponseEnvelope(
            success=False,
            message="Seat reserved by another passenger",
            errors=[
                ErrorItem(
                    code="SEAT_RESERVED_BY_OTHER",
                    message="Seat is reserved by a different passenger.",
                )
            ],
        )

    # Generar ticket
    ticket = Ticket(
        id=uuid4(),
        ticket_number=f"T-{uuid4().hex[:12].upper()}",
        passenger_id=passenger.id,
        ticket_status="PAID",
        price_paid=0,
        pdf_path=None,
        lamport_time=0,
        flight_id=flight.id,
        seat_id=seat.id,
    )

    # Actualizar estados
    seat.seat_state = "SOLD"

    session.add(ticket)
    session.commit()

    info = TicketInfo(
        id=ticket.id,
        ticketNumber=ticket.ticket_number,
        passengerId=ticket.passenger_id,
        flightId=ticket.flight_id,
        seatId=ticket.seat_id,
        ticketStatus=ticket.ticket_status,
    )

    return ResponseEnvelope(success=True, message="Ticket purchased", data=info)
