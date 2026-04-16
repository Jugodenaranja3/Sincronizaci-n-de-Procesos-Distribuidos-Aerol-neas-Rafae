"""Routers públicos de negocio (Persona 2)."""

from __future__ import annotations

from typing import List
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, select, text
from sqlalchemy.orm import Session

from .schemas import (
    AirportInfo,
    DashboardSummaryInfo,
    EntryCityAnalyticsItem,
    ErrorItem,
    FleetAircraftInfo,
    FlightDashboardInfo,
    FlightDetail,
    FlightGenerateRequest,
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
    SyncMetricsInfo,
    TicketInfo,
    TicketPurchaseCreate,
    TicketReceiptInfo,
)
from .services import FlightService, RouteService
from .mongo_services import (
    MongoFlightService,
    MongoPassengerService,
    MongoRouteService,
    MongoReservationService,
    MongoTicketService,
    MongoRefundService,
    MongoFlightPassengerService,
    MongoTicketReceiptService,
    MongoDashboardService,
)
#heriberto vargas
#heriberto vargas
from ..settings import get_config
from ..backend_data.database import get_session_factory, get_optional_db_session, mongo_client, mongo_client
from ..backend_data.models import Airport, Flight, Passenger, Reservation, RouteEdge, Seat, Ticket
from ..backend_data.repositories.event_persistence import persist_distributed_event
from ..backend_data.seat_state_utils import update_flight_seat_counters
from ..backend_data.time_utils import utc_now_ms
from ..sync_runtime.constants import (
    ENTITY_TYPE_SEAT,
    EVENT_TYPE_RESERVATION_CANCELLED,
    EVENT_TYPE_SEAT_RESERVED,
    EVENT_TYPE_SEAT_SOLD,
    EVENT_TYPE_TICKET_REFUND_REQUESTED,
    EVENT_TYPE_TICKET_REFUNDED,
)
from ..sync_runtime.internal_errors import DistributedOperationAbortError, DistributedTimeoutError
from ..sync_runtime.runtime_context import get_current_node_id, get_distributed_operation_service
from config.app_settings import (
    API_V1_PREFIX,
    REFUND_PROPAGATION_DELAY_MINUTES,
    ROUTE_PRIMARY_CRITERION,
    ROUTE_SECONDARY_CRITERION,
)


router = APIRouter(prefix=API_V1_PREFIX, tags=["api-v1"])


# ---------------------------------------------------------------------------
# Helpers — fare resolution and counter synchronisation
# ---------------------------------------------------------------------------

def _resolve_fare(session: Session, flight: Flight, seat_class: str) -> int:
    """Return the itinerary fare for this flight's OD pair.

    Resolution order:
    1. Direct RouteEdge for the exact flight OD pair (common case).
    2. If no direct edge exists, sum the segment fares along the lowest-cost
       Dijkstra path through the route_edges graph.  This handles flights
       whose origin→destination has no direct matrix entry but is reachable
       via intermediate airports.
    3. Returns 0 only when no path exists at all — never silently under-prices
       a multi-hop itinerary.
    """
    origin = flight.origin_airport_code
    destination = flight.destination_airport_code

    # Fast path: direct edge
    edge: RouteEdge | None = session.scalars(
        select(RouteEdge).where(
            RouteEdge.origin_airport_code == origin,
            RouteEdge.destination_airport_code == destination,
        )
    ).first()
    if edge is not None:
        return int(edge.first_class_base_cost if seat_class == "FIRST" else edge.economy_base_cost)

    # Fallback: Dijkstra over route_edges graph
    result = RouteService(session).compute_optimal_routes(origin, destination)
    if result is None:
        return 0
    path_cost, _path_time, by_pair = result
    path = path_cost or []
    total = 0
    for i in range(len(path) - 1):
        seg = by_pair.get((path[i], path[i + 1]))
        if seg is not None:
            total += int(seg.first_class_base_cost if seat_class == "FIRST" else seg.economy_base_cost)
    return total


def _build_ticket_verifiable_credential(
    cfg,
    ticket_id: str,
    ticket_number: str,
    passenger_name: str,
    passenger_email: str,
    passport_number: str,
    flight_code: str,
    origin: str,
    destination: str,
    departure_utc_ms: int | None,
    seat_number: str,
    price: int,
    ticket_status: str,
) -> str:
    """Create a signed Verifiable Credential JWT payload for wallet QR usage."""
    import jwt
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    issued_at = int(now.timestamp())
    expiration = issued_at + 60 * 60 * 24 * 30

    credential_subject = {
        "id": f"urn:uuid:{ticket_id}",
        "ticketNumber": ticket_number,
        "ticketId": ticket_id,
        "passengerName": passenger_name,
        "passengerEmail": passenger_email,
        "passportNumber": passport_number,
        "flightCode": flight_code,
        "origin": origin,
        "destination": destination,
        "departureUtcMs": departure_utc_ms or issued_at * 1000,
        "seatNumber": seat_number,
        "pricePaid": price,
        "ticketStatus": ticket_status,
    }

    payload = {
        "iss": cfg.jwt_issuer,
        "sub": ticket_number or ticket_id,
        "aud": "arp-wallet",
        "iat": issued_at,
        "exp": expiration,
        "vc": {
            "@context": [
                "https://www.w3.org/2018/credentials/v1",
                "https://w3id.org/security/v1",
            ],
            "type": ["VerifiableCredential", "BoardingPassCredential"],
            "credentialSubject": credential_subject,
            "credentialSchema": {
                "id": "https://aerolineas-arp.local/schemas/boarding-pass-v1",
                "type": "JsonSchemaValidator2018",
            },
        },
    }

    token = jwt.encode(payload, cfg.jwt_secret, algorithm=cfg.jwt_algorithm)
    if isinstance(token, bytes):
        token = token.decode("utf-8")
    return token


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
    departure_date: str | None = Query(default=None, alias="departureDate", description="Fecha de salida en formato YYYY-MM-DD"),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[list[FlightSummary]]:
    """Búsqueda simple de vuelos por origen/destino.

    Para la práctica se filtra únicamente por códigos de aeropuerto y se limita
    el número de resultados para evitar respuestas enormes.
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoFlightService()
        flights = service.search_flights(origin=origin, destination=destination, limit=limit)

        items: list[FlightSummary] = [
            FlightSummary(
                id=str(f["_id"]),
                flightCode=f.get("flightCode", ""),
                originAirportCode=f.get("originAirportCode", ""),
                destinationAirportCode=f.get("destinationAirportCode", ""),
                scheduledDepartureUtcMs=f.get("scheduledDepartureDateTimeUtcMs", 0),
                status=f.get("status", ""),
                economyPrice=f.get("economyPrice"),
                firstClassPrice=f.get("firstClassPrice"),
                isDirect=f.get("isDirect", True),
                stopoverAirports=f.get("stopoverAirports"),
            )
            for f in flights
        ]
    else:
        service = FlightService(session)
        flights = service.search_flights(origin=origin, destination=destination, departure_date=departure_date, limit=limit)

        items: list[FlightSummary] = [
            FlightSummary(
                id=f.id,
                flightCode=f.flight_code,
                originAirportCode=f.origin_airport_code,
                destinationAirportCode=f.destination_airport_code,
                scheduledDepartureUtcMs=f.scheduled_departure_utc_ms,
                status=f.status,
                economyPrice=f.economy_price,
                firstClassPrice=f.first_class_price,
                isDirect=f.is_direct,
                stopoverAirports=f.stopover_airports,
            )
            for f in flights
        ]

    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Flights found", data=items, meta=meta)


@router.post(
    "/flights/generate",
    response_model=ResponseEnvelope[List[FlightSummary]],
)
def generate_flights(
    payload: dict,
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[List[FlightSummary]]:
    """Generar vuelos para una ruta específica."""
    origin = payload.get("origin")
    destination = payload.get("destination")
    departure_date = payload.get("departureDate")

    service = FlightService(session)
    flights = service.generate_flights_for_route(origin, destination, departure_date)

    items = [
        FlightSummary(
            id=f.id,
            flightCode=f.flight_code,
            originAirportCode=f.origin_airport_code,
            destinationAirportCode=f.destination_airport_code,
            scheduledDepartureUtcMs=f.scheduled_departure_utc_ms,
            status=f.status,
            economyPrice=f.economy_price,
            firstClassPrice=f.first_class_price,
            isDirect=f.is_direct,
            stopoverAirports=f.stopover_airports,
        )
        for f in flights
    ]

    return ResponseEnvelope(success=True, message="Flights generated", data=items)


@router.get(
    "/flights/{flight_id}",
    response_model=ResponseEnvelope[FlightDetail],
)
def get_flight_detail(
    flight_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[FlightDetail]:
    """Detalle de un vuelo por ID (UUID)."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoFlightService()
        flight = service.get_flight(str(flight_id))
        if not flight:
            raise HTTPException(status_code=404, detail="Flight not found")

        detail = FlightDetail(
            id=flight["_id"],
            flightCode=flight.get("flightCode", ""),
            originAirportCode=flight.get("originAirportCode", ""),
            destinationAirportCode=flight.get("destinationAirportCode", ""),
            scheduledDepartureUtcMs=flight.get("scheduledDepartureDateTimeUtcMs", 0),
            status=flight.get("status", ""),
            aircraftId=None,
            aircraftRegistration=flight.get("aircraftRegistration"),
            aircraftFleetId=flight.get("aircraftFleetId"),
            economySeatsTotal=None,
            firstClassSeatsTotal=None,
            economySeatsAvailable=None,
            firstClassSeatsAvailable=None,
            economySeatsSold=None,
            firstClassSeatsSold=None,
            economySeatsReserved=None,
            firstClassSeatsReserved=None,
        )
    else:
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
            aircraftId=flight.aircraft_id,
            aircraftRegistration=flight.aircraft_registration,
            aircraftFleetId=flight.aircraft_fleet_id,
            economySeatsTotal=flight.economy_seats_total,
            firstClassSeatsTotal=flight.first_class_seats_total,
            economySeatsAvailable=flight.economy_seats_available,
            firstClassSeatsAvailable=flight.first_class_seats_available,
            economySeatsSold=flight.economy_seats_sold,
            firstClassSeatsSold=flight.first_class_seats_sold,
            economySeatsReserved=flight.economy_seats_reserved,
            firstClassSeatsReserved=flight.first_class_seats_reserved,
        )
    return ResponseEnvelope(success=True, message="Flight detail", data=detail)


@router.get(
    "/airports",
    response_model=ResponseEnvelope[list[AirportInfo]],
)
def list_airports(
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[list[AirportInfo]]:
    """List airports registered in the database."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        return ResponseEnvelope(
            success=False,
            message="Airports are not available from Mongo node",
            data=[],
            errors=[ErrorItem(code="UNSUPPORTED_NODE", message="Airport list is available only from PostgreSQL nodes.")],
        )

    route_airport_codes = session.scalars(
        select(RouteEdge.origin_airport_code).union(select(RouteEdge.destination_airport_code))
    ).all()

    airports = session.scalars(
        select(Airport)
        .where(
            Airport.is_active == True,
            Airport.code.in_(route_airport_codes),
        )
        .order_by(Airport.code)
    ).all()

    items = [
        AirportInfo(
            code=a.code,
            cityName=a.city_name,
            countryCode=a.country_code,
            utcOffsetMinutes=a.utc_offset_minutes,
            isActive=a.is_active,
        )
        for a in airports
    ]

    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Airport list", data=items, meta=meta)


@router.get(
    "/flights/{flight_id}/seats",
    response_model=ResponseEnvelope[list[SeatInfo]],
)
def get_flight_seats(
    flight_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[list[SeatInfo]]:
    """Mapa de asientos de un vuelo.

    Devuelve la lista plana de asientos con número, clase y estado actual.
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoFlightService()
        flight = service.get_flight(str(flight_id))
        if not flight:
            raise HTTPException(status_code=404, detail="Flight not found")

        seats = service.list_seats_for_flight(str(flight_id))
        items: list[SeatInfo] = [
            SeatInfo(
                id=s["_id"],
                seatNumber=s.get("seatNumber", ""),
                seatClass=s.get("seatClass", ""),
                seatState=s.get("seatState", ""),
            )
            for s in seats
        ]
    else:
        service = FlightService(session)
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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[OptimalRoutesInfo]:
    """Calcular rutas óptimas entre dos aeropuertos.

    Usa Dijkstra sobre la tabla RouteEdge y devuelve dos variantes
    cuando sea posible: por menor costo y por menor tiempo.
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoRouteService()
    else:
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
        total_first_class_cost = 0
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

            if cfg.node_id == "NODE_3":
                total_cost += int(edge.get("economyBaseCost", 0) or 0)
                total_first_class_cost += int(edge.get("firstClassBaseCost", 0) or 0)
                total_time += int(edge.get("durationMinutes", 0) or 0)
            else:
                total_cost += int(edge.economy_base_cost)
                total_first_class_cost += int(edge.first_class_base_cost)
                total_time += int(edge.duration_minutes or 0)

        return RouteVariantInfo(
            criterion=criterion,
            totalCost=total_cost,
            totalFirstClassCost=total_first_class_cost,
            totalTimeMinutes=total_time,
            segments=segments,
        )

    # If a direct route exists, it should be returned exclusively.
    if path_cost == [origin.strip().upper(), destination.strip().upper()] or path_time == [origin.strip().upper(), destination.strip().upper()]:
        variants = [build_variant([origin.strip().upper(), destination.strip().upper()], ROUTE_PRIMARY_CRITERION)]
    else:
        variants = []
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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[ReservationInfo]:
    """Crear una reserva de asiento.

    Reglas básicas:
    - El vuelo debe existir.
    - El asiento debe existir para ese vuelo.
    - El asiento debe estar en estado AVAILABLE.
    - Si el pasajero no existe, se crea por pasaporte.
    """

    # Validar entryNodeId
    if payload.entry_node_id and payload.entry_node_id not in ["NODE_1", "NODE_2"]:
        return ResponseEnvelope(
            success=False,
            message="Invalid entry node",
            errors=[ErrorItem(code="INVALID_ENTRY_NODE", message="Entry node must be NODE_1 or NODE_2")],
        )

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoReservationService()
        result, error_code = service.create_reservation(
            flight_id=str(payload.flight_id),
            seat_number=payload.seat_number,
            passport_number=payload.passport_number,
            full_name=payload.full_name,
            email=payload.email,
        )

        if error_code == "SEAT_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Seat not found",
                errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat does not exist for this flight")],
            )

        if error_code == "SEAT_NOT_AVAILABLE":
            return ResponseEnvelope(
                success=False,
                message="Seat not available",
                errors=[ErrorItem(code="SEAT_NOT_AVAILABLE", message="Seat is not AVAILABLE")],
            )

        if error_code == "RESERVATION_EXISTS":
            return ResponseEnvelope(
                success=False,
                message="Seat already reserved",
                errors=[ErrorItem(code="RESERVATION_EXISTS", message="There is already a reservation for this seat.")],
            )

        reservation = result["reservation"]
        seat = result["seat"]

        info = ReservationInfo(
            id=reservation["_id"],
            flightId=reservation["flightId"],
            seatId=reservation["seatId"],
            seatNumber=seat["seatNumber"],
            reservationStatus=reservation["reservationStatus"],
        )

        return ResponseEnvelope(success=True, message="Seat reserved", data=info)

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

    # Provisional: mark seat reserved and stage all objects
    seat.seat_state = "RESERVED"
    session.add(reservation)

    # Flush to assign DB IDs without committing — required before distributed call
    session.flush()

    # --- Distributed validation (strong consistency) ---
    request_id = f"REQ-{uuid4().hex[:12].upper()}"
    dos = get_distributed_operation_service()
    entry_extra: dict = {}
    if payload.entry_city:
        entry_extra["entryCity"] = payload.entry_city
    if payload.entry_node_id:
        entry_extra["entryNodeId"] = payload.entry_node_id

    try:
        op_result = dos.start_distributed_operation(
            request_id=request_id,
            operation_name="reserve_seat",
            event_type=EVENT_TYPE_SEAT_RESERVED,
            flight_id=str(flight.id),
            seat_id=str(seat.id),
            seat_state_before="AVAILABLE",
            seat_state_after="RESERVED",
            passenger_id=str(passenger.id),
            reservation_id=str(reservation.id),
            entity_type=ENTITY_TYPE_SEAT,
            operation_started_at_ms=now_ms,
            extra_payload=entry_extra or None,
        )
    except (DistributedTimeoutError, DistributedOperationAbortError) as exc:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Distributed operation failed before replication",
            errors=[ErrorItem(code="DISTRIBUTED_TIMEOUT", message=str(exc))],
        )

    if op_result.reverted:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Seat reservation rejected: replication could not reach all nodes",
            errors=[ErrorItem(code="DISTRIBUTED_REPLICATION_FAILED", message=op_result.message)],
        )

    final = dos.finalize_distributed_operation(
        request_id=request_id,
        event=op_result.event,
        operation_name="reserve_seat",
        operation_started_at_ms=now_ms,
        wait_for_peer_acks=True,
    )

    if not final.confirmed:
        session.rollback()
        dos.clear_operation_state(op_result.distributed_event_id)
        return ResponseEnvelope(
            success=False,
            message="Seat reservation could not be confirmed across nodes",
            errors=[ErrorItem(code="DISTRIBUTED_NOT_CONFIRMED", message=final.message)],
        )

    # Confirmed — finalize seat audit fields and persist the distributed event record
    seat.last_state_changed_at_utc_ms = now_ms
    seat.last_state_changed_by_node_id = get_current_node_id()
    seat.version = (seat.version or 0) + 1
    update_flight_seat_counters(flight, seat.seat_class, "AVAILABLE", "RESERVED")

    persist_distributed_event(
        session,
        event_type=op_result.event.eventType,
        entity_type=op_result.event.entityType,
        entity_id=op_result.event.entityId,
        flight_id=op_result.event.flightId,
        seat_id=op_result.event.seatId,
        reservation_id=op_result.event.reservationId or "",
        ticket_id=op_result.event.ticketId or "",
        passenger_id=op_result.event.passengerId or "",
        origin_node_id=op_result.event.originNodeId,
        lamport_time=op_result.event.lamportTime,
        vector_clock=list(op_result.event.vectorClock),
        physical_timestamp_ms=op_result.event.physicalTimestamp,
        payload_json=dict(op_result.event.payloadJson),
        event_status="CONFIRMED",
    )

    session.commit()
    dos.clear_operation_state(op_result.distributed_event_id)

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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[ReservationInfo]:
    """Cancelar una reserva de asiento.

    Reglas básicas:
    - La reserva debe existir.
    - Si ya existe un ticket PAID para ese asiento/pasajero, no se puede cancelar.
    - Si el asiento está SOLD, tampoco se libera (flujo de refund va por otro endpoint).
    - Si todo es válido, la reserva pasa a CANCELLED y el asiento vuelve a AVAILABLE.
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoReservationService()
        result, error_code = service.cancel_reservation(
            reservation_id=str(reservation_id),
        )

        if error_code == "RESERVATION_NOT_FOUND":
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

        if error_code == "SEAT_NOT_FOUND":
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

        if error_code == "RESERVATION_NOT_ACTIVE":
            return ResponseEnvelope(
                success=False,
                message="Reservation is not active",
                errors=[
                    ErrorItem(
                        code="RESERVATION_NOT_ACTIVE",
                        message="Only ACTIVE reservations can be cancelled.",
                    )
                ],
            )

        if error_code == "SEAT_SOLD":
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

        reservation = result["reservation"]
        seat = result["seat"]

        info = ReservationInfo(
            id=reservation["_id"],
            flightId=reservation["flightId"],
            seatId=reservation["seatId"],
            seatNumber=seat["seatNumber"],
            reservationStatus=reservation["reservationStatus"],
        )

        return ResponseEnvelope(success=True, message="Reservation cancelled", data=info)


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

    # Provisional: apply state changes before distributed validation
    seat_state_before = seat.seat_state  # capture actual pre-cancel state
    reservation.reservation_status = "CANCELLED"
    seat.seat_state = "AVAILABLE"

    session.flush()

    # --- Distributed validation (strong consistency) ---
    now_ms = utc_now_ms()
    request_id = f"REQ-{uuid4().hex[:12].upper()}"
    dos = get_distributed_operation_service()
    try:
        op_result = dos.start_distributed_operation(
            request_id=request_id,
            operation_name="cancel_reservation",
            event_type=EVENT_TYPE_RESERVATION_CANCELLED,
            flight_id=str(reservation.flight_id),
            seat_id=str(seat.id),
            seat_state_before=seat_state_before,
            seat_state_after="AVAILABLE",
            passenger_id=str(reservation.passenger_id),
            reservation_id=str(reservation.id),
            entity_type=ENTITY_TYPE_SEAT,
            operation_started_at_ms=now_ms,
        )
    except (DistributedTimeoutError, DistributedOperationAbortError) as exc:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Distributed operation failed before replication",
            errors=[ErrorItem(code="DISTRIBUTED_TIMEOUT", message=str(exc))],
        )

    if op_result.reverted:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Reservation cancellation rejected: replication could not reach all nodes",
            errors=[ErrorItem(code="DISTRIBUTED_REPLICATION_FAILED", message=op_result.message)],
        )

    final = dos.finalize_distributed_operation(
        request_id=request_id,
        event=op_result.event,
        operation_name="cancel_reservation",
        operation_started_at_ms=now_ms,
        wait_for_peer_acks=True,
    )

    if not final.confirmed:
        session.rollback()
        dos.clear_operation_state(op_result.distributed_event_id)
        return ResponseEnvelope(
            success=False,
            message="Reservation cancellation could not be confirmed across nodes",
            errors=[ErrorItem(code="DISTRIBUTED_NOT_CONFIRMED", message=final.message)],
        )

    # Confirmed — finalize seat audit fields and persist the distributed event record
    seat.last_state_changed_at_utc_ms = now_ms
    seat.last_state_changed_by_node_id = get_current_node_id()
    seat.version = (seat.version or 0) + 1
    _cancel_flight = session.get(Flight, reservation.flight_id)
    if _cancel_flight is not None:
        update_flight_seat_counters(_cancel_flight, seat.seat_class, seat_state_before, "AVAILABLE")

    persist_distributed_event(
        session,
        event_type=op_result.event.eventType,
        entity_type=op_result.event.entityType,
        entity_id=op_result.event.entityId,
        flight_id=op_result.event.flightId,
        seat_id=op_result.event.seatId,
        reservation_id=op_result.event.reservationId or "",
        ticket_id=op_result.event.ticketId or "",
        passenger_id=op_result.event.passengerId or "",
        origin_node_id=op_result.event.originNodeId,
        lamport_time=op_result.event.lamportTime,
        vector_clock=list(op_result.event.vectorClock),
        physical_timestamp_ms=op_result.event.physicalTimestamp,
        payload_json=dict(op_result.event.payloadJson),
        event_status="CONFIRMED",
    )

    session.commit()
    dos.clear_operation_state(op_result.distributed_event_id)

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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[PassengerInfo]:
    """Buscar pasajero por número de pasaporte."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoPassengerService()
        passenger = service.find_by_passport(passport_number)
        if not passenger:
            return ResponseEnvelope(
                success=False,
                message="Passenger not found",
                errors=[ErrorItem(code="PASSENGER_NOT_FOUND", message="Passenger does not exist")],
            )

        info = PassengerInfo(
            id=passenger["_id"],
            passportNumber=passenger.get("passportNumber", ""),
            fullName=passenger.get("fullName", ""),
            email=passenger.get("email"),
        )
    else:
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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[PassengerInfo]:
    """Alta idempotente de pasajero por pasaporte.

    Si el pasajero ya existe (mismo passportNumber), se devuelve el existente.
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoPassengerService()
        passenger, created = service.create_or_get_passenger(
            passport_number=payload.passport_number,
            full_name=payload.full_name,
            email=payload.email,
        )

        info = PassengerInfo(
            id=passenger["_id"],
            passportNumber=passenger.get("passportNumber", ""),
            fullName=passenger.get("fullName", ""),
            email=passenger.get("email"),
        )

        msg = "Passenger created" if created else "Passenger already exists"
        return ResponseEnvelope(success=True, message=msg, data=info)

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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[list[PassengerInfo]]:
    """Listar pasajeros asociados a un vuelo.

    Incluye pasajeros con reservas o tickets para ese vuelo (conjunto unión).
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoFlightPassengerService()
        passengers = service.list_passengers_for_flight(str(flight_id))

        items = [
            PassengerInfo(
                id=p["_id"],
                passportNumber=p.get("passportNumber", ""),
                fullName=p.get("fullName", ""),
                email=p.get("email"),
            )
            for p in passengers
        ]

        meta = ResponseMeta(total=len(items), page=None, pageSize=None)
        return ResponseEnvelope(success=True, message="Flight passengers", data=items, meta=meta)

    flight: Flight | None = session.get(Flight, flight_id)
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")

    r_stmt: Select[tuple[Passenger]] = (
        select(Passenger)
        .join(Reservation, Reservation.passenger_id == Passenger.id)
        .where(Reservation.flight_id == flight_id)
    )
    passengers_from_res = list(session.scalars(r_stmt).all())

    t_stmt: Select[tuple[Passenger]] = (
        select(Passenger)
        .join(Ticket, Ticket.passenger_id == Passenger.id)
        .where(Ticket.flight_id == flight_id)
    )
    passengers_from_tickets = list(session.scalars(t_stmt).all())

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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[TicketInfo]:
    """Comprar un asiento.

    Reglas básicas:
    - El vuelo y el asiento deben existir.
    - No se puede comprar un asiento en estado SOLD.
    - Si el asiento está RESERVED por otro pasajero, se rechaza.
    - Si está AVAILABLE o RESERVED por el mismo pasajero, se genera un ticket PAID
      y el asiento pasa a SOLD.
    """

    # Validar entryNodeId
    if payload.entry_node_id and payload.entry_node_id not in ["NODE_1", "NODE_2"]:
        return ResponseEnvelope(
            success=False,
            message="Invalid entry node",
            errors=[ErrorItem(code="INVALID_ENTRY_NODE", message="Entry node must be NODE_1 or NODE_2")],
        )

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoTicketService()
        result, error_code = service.purchase_ticket(
            flight_id=str(payload.flight_id),
            seat_number=payload.seat_number,
            passport_number=payload.passport_number,
            full_name=payload.full_name,
            email=payload.email,
        )

        if error_code == "SEAT_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Seat not found",
                errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat does not exist for this flight")],
            )

        if error_code == "SEAT_SOLD":
            return ResponseEnvelope(
                success=False,
                message="Seat already sold",
                errors=[ErrorItem(code="SEAT_SOLD", message=f"Seat {payload.seat_number} is already SOLD.")],
            )

        if error_code == "SEAT_RESERVED_BY_OTHER":
            return ResponseEnvelope(
                success=False,
                message="Seat reserved by another passenger",
                errors=[ErrorItem(code="SEAT_RESERVED_BY_OTHER", message="Seat is reserved by a different passenger.")],
            )

        ticket = result["ticket"]

        info = TicketInfo(
            id=ticket["_id"],
            ticketNumber=ticket["ticketNumber"],
            passengerId=ticket["passengerId"],
            flightId=ticket["flightId"],
            seatId=ticket["seatId"],
            ticketStatus=ticket["ticketStatus"],
        )

        return ResponseEnvelope(success=True, message="Ticket purchased", data=info)
 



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

    # Provisional: create ticket and mark seat sold before distributed validation
    seat_state_before = seat.seat_state  # AVAILABLE or RESERVED
    ticket = Ticket(
        id=uuid4(),
        ticket_number=f"T-{uuid4().hex[:12].upper()}",
        passenger_id=passenger.id,
        ticket_status="PAID",
        price_paid=_resolve_fare(session, flight, seat.seat_class),
        issued_at_utc_ms=utc_now_ms(),
        pdf_path=None,
        lamport_time=0,
        flight_id=flight.id,
        seat_id=seat.id,
    )
    seat.seat_state = "SOLD"

    session.add(ticket)
    session.flush()

    # --- Distributed validation (strong consistency) ---
    now_ms = utc_now_ms()
    request_id = f"REQ-{uuid4().hex[:12].upper()}"
    dos = get_distributed_operation_service()
    purchase_entry_extra: dict = {}
    if payload.entry_city:
        purchase_entry_extra["entryCity"] = payload.entry_city
    if payload.entry_node_id:
        purchase_entry_extra["entryNodeId"] = payload.entry_node_id
    try:
        op_result = dos.start_distributed_operation(
            request_id=request_id,
            operation_name="purchase_ticket",
            event_type=EVENT_TYPE_SEAT_SOLD,
            flight_id=str(flight.id),
            seat_id=str(seat.id),
            seat_state_before=seat_state_before,
            seat_state_after="SOLD",
            passenger_id=str(passenger.id),
            reservation_id=str(reservation.id) if reservation else "",
            ticket_id=str(ticket.id),
            entity_type=ENTITY_TYPE_SEAT,
            operation_started_at_ms=now_ms,
            extra_payload=purchase_entry_extra or None,
        )
    except (DistributedTimeoutError, DistributedOperationAbortError) as exc:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Distributed operation failed before replication",
            errors=[ErrorItem(code="DISTRIBUTED_TIMEOUT", message=str(exc))],
        )

    if op_result.reverted:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Ticket purchase rejected: replication could not reach all nodes",
            errors=[ErrorItem(code="DISTRIBUTED_REPLICATION_FAILED", message=op_result.message)],
        )

    final = dos.finalize_distributed_operation(
        request_id=request_id,
        event=op_result.event,
        operation_name="purchase_ticket",
        operation_started_at_ms=now_ms,
        wait_for_peer_acks=True,
    )

    if not final.confirmed:
        session.rollback()
        dos.clear_operation_state(op_result.distributed_event_id)
        return ResponseEnvelope(
            success=False,
            message="Ticket purchase could not be confirmed across nodes",
            errors=[ErrorItem(code="DISTRIBUTED_NOT_CONFIRMED", message=final.message)],
        )

    # Confirmed — finalize seat audit fields and persist the distributed event record
    seat.last_state_changed_at_utc_ms = now_ms
    seat.last_state_changed_by_node_id = get_current_node_id()
    seat.version = (seat.version or 0) + 1
    update_flight_seat_counters(flight, seat.seat_class, seat_state_before, "SOLD")

    persist_distributed_event(
        session,
        event_type=op_result.event.eventType,
        entity_type=op_result.event.entityType,
        entity_id=op_result.event.entityId,
        flight_id=op_result.event.flightId,
        seat_id=op_result.event.seatId,
        reservation_id=op_result.event.reservationId or "",
        ticket_id=op_result.event.ticketId or "",
        passenger_id=op_result.event.passengerId or "",
        origin_node_id=op_result.event.originNodeId,
        lamport_time=op_result.event.lamportTime,
        vector_clock=list(op_result.event.vectorClock),
        physical_timestamp_ms=op_result.event.physicalTimestamp,
        payload_json=dict(op_result.event.payloadJson),
        event_status="CONFIRMED",
    )

    session.commit()
    dos.clear_operation_state(op_result.distributed_event_id)

    info = TicketInfo(
        id=ticket.id,
        ticketNumber=ticket.ticket_number,
        passengerId=ticket.passenger_id,
        flightId=ticket.flight_id,
        seatId=ticket.seat_id,
        ticketStatus=ticket.ticket_status,
    )

    return ResponseEnvelope(success=True, message="Ticket purchased", data=info)


@router.post(
    "/tickets/{ticket_id}/refund-request",
    response_model=ResponseEnvelope[TicketInfo],
)
def refund_request(
    ticket_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[TicketInfo]:
    """Solicitar reembolso de un ticket.

    Reglas:
    - El ticket debe estar en estado PAID.
    - El asiento asociado debe existir.
    - Operación de fuerte consistencia: se requiere confirmación distribuida.
    - Resultado: ticket → REFUND_PENDING, asiento → REFUND_PENDING (asiento bloqueado).
    """


    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoRefundService()
        result, error_code = service.refund_request(
            ticket_id=str(ticket_id),
        )

        if error_code == "TICKET_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Ticket not found",
                errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
            )

        if error_code == "TICKET_NOT_PAID":
            return ResponseEnvelope(
                success=False,
                message="Ticket is not eligible for refund",
                errors=[
                    ErrorItem(
                        code="TICKET_NOT_PAID",
                        message="Only PAID tickets can be refunded.",
                    )
                ],
            )

        if error_code == "SEAT_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Seat not found for ticket",
                errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat associated to ticket does not exist")],
            )

        ticket = result["ticket"]

        info = TicketInfo(
            id=ticket["_id"],
            ticketNumber=ticket["ticketNumber"],
            passengerId=ticket["passengerId"],
            flightId=ticket["flightId"],
            seatId=ticket["seatId"],
            ticketStatus=ticket["ticketStatus"],
        )

        return ResponseEnvelope(success=True, message="Refund requested — seat is blocked", data=info)
#heriberto vargas

    ticket: Ticket | None = session.get(Ticket, ticket_id)
    if not ticket:
        return ResponseEnvelope(
            success=False,
            message="Ticket not found",
            errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
        )

    if ticket.ticket_status != "PAID":
        return ResponseEnvelope(
            success=False,
            message="Ticket is not eligible for refund",
            errors=[
                ErrorItem(
                    code="TICKET_NOT_PAID",
                    message=f"Ticket status is {ticket.ticket_status!r}; only PAID tickets can be refunded.",
                )
            ],
        )

    seat: Seat | None = session.get(Seat, ticket.seat_id)
    if not seat:
        return ResponseEnvelope(
            success=False,
            message="Seat not found for ticket",
            errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat associated to ticket does not exist")],
        )

    # Provisional state changes
    seat_state_before = seat.seat_state
    ticket.ticket_status = "REFUND_PENDING"
    seat.seat_state = "REFUND_PENDING"
    session.flush()

    # --- Distributed validation (strong consistency) ---
    now_ms = utc_now_ms()
    request_id = f"REQ-{uuid4().hex[:12].upper()}"
    dos = get_distributed_operation_service()
    try:
        op_result = dos.start_distributed_operation(
            request_id=request_id,
            operation_name="refund_request",
            event_type=EVENT_TYPE_TICKET_REFUND_REQUESTED,
            flight_id=str(ticket.flight_id) if ticket.flight_id else "",
            seat_id=str(seat.id),
            seat_state_before=seat_state_before,
            seat_state_after="REFUND_PENDING",
            passenger_id=str(ticket.passenger_id),
            ticket_id=str(ticket.id),
            entity_type=ENTITY_TYPE_SEAT,
            operation_started_at_ms=now_ms,
        )
    except (DistributedTimeoutError, DistributedOperationAbortError) as exc:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Distributed operation failed before replication",
            errors=[ErrorItem(code="DISTRIBUTED_TIMEOUT", message=str(exc))],
        )

    if op_result.reverted:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Refund request rejected: replication could not reach all nodes",
            errors=[ErrorItem(code="DISTRIBUTED_REPLICATION_FAILED", message=op_result.message)],
        )

    final = dos.finalize_distributed_operation(
        request_id=request_id,
        event=op_result.event,
        operation_name="refund_request",
        operation_started_at_ms=now_ms,
        wait_for_peer_acks=True,
    )

    if not final.confirmed:
        session.rollback()
        dos.clear_operation_state(op_result.distributed_event_id)
        return ResponseEnvelope(
            success=False,
            message="Refund request could not be confirmed across nodes",
            errors=[ErrorItem(code="DISTRIBUTED_NOT_CONFIRMED", message=final.message)],
        )

    # Confirmed — update seat audit fields and persist distributed event
    seat.last_state_changed_at_utc_ms = now_ms
    seat.last_state_changed_by_node_id = get_current_node_id()
    seat.version = (seat.version or 0) + 1
    if ticket.flight_id:
        update_flight_seat_counters(
            session.get(Flight, ticket.flight_id), seat.seat_class, seat_state_before, "REFUND_PENDING"
        )

    persist_distributed_event(
        session,
        event_type=op_result.event.eventType,
        entity_type=op_result.event.entityType,
        entity_id=op_result.event.entityId,
        flight_id=op_result.event.flightId,
        seat_id=op_result.event.seatId,
        reservation_id=op_result.event.reservationId or "",
        ticket_id=op_result.event.ticketId or "",
        passenger_id=op_result.event.passengerId or "",
        origin_node_id=op_result.event.originNodeId,
        lamport_time=op_result.event.lamportTime,
        vector_clock=list(op_result.event.vectorClock),
        physical_timestamp_ms=op_result.event.physicalTimestamp,
        payload_json=dict(op_result.event.payloadJson),
        event_status="CONFIRMED",
    )

    session.commit()
    dos.clear_operation_state(op_result.distributed_event_id)

    info = TicketInfo(
        id=ticket.id,
        ticketNumber=ticket.ticket_number,
        passengerId=ticket.passenger_id,
        flightId=ticket.flight_id,
        seatId=ticket.seat_id,
        ticketStatus=ticket.ticket_status,
    )

    return ResponseEnvelope(success=True, message="Refund requested — seat is blocked", data=info)


@router.post(
    "/tickets/{ticket_id}/refund-confirm",
    response_model=ResponseEnvelope[TicketInfo],
)
def refund_confirm(
    ticket_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[TicketInfo]:
    """Confirmar el reembolso de un ticket (consistencia eventual).

    Reglas:
    - El ticket debe estar en estado REFUND_PENDING.
    - La demora de 15 minutos es semántica del flujo de negocio; el llamador
      es responsable de no invocar este endpoint antes de que transcurra ese plazo.
    - Consistencia eventual: se replica a los nodos pares pero la operación se
      confirma localmente aunque la replicación sea parcial.
    - Resultado: ticket → REFUNDED, asiento → REFUNDED_AVAILABLE.
    """

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoRefundService()
        result, error_code = service.refund_confirm(
            ticket_id=str(ticket_id),
        )

        if error_code == "TICKET_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Ticket not found",
                errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
            )

        if error_code == "TICKET_NOT_REFUND_PENDING":
            return ResponseEnvelope(
                success=False,
                message="Ticket is not pending refund",
                errors=[
                    ErrorItem(
                        code="TICKET_NOT_REFUND_PENDING",
                        message="Only REFUND_PENDING tickets can be confirmed.",
                    )
                ],
            )

        if error_code == "SEAT_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Seat not found for ticket",
                errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat associated to ticket does not exist")],
            )

        ticket = result["ticket"]

        info = TicketInfo(
            id=ticket["_id"],
            ticketNumber=ticket["ticketNumber"],
            passengerId=ticket["passengerId"],
            flightId=ticket["flightId"],
            seatId=ticket["seatId"],
            ticketStatus=ticket["ticketStatus"],
        )

        return ResponseEnvelope(success=True, message="Refund confirmed — seat is REFUNDED_AVAILABLE", data=info)
#heriberto vargas

    ticket: Ticket | None = session.get(Ticket, ticket_id)
    if not ticket:
        return ResponseEnvelope(
            success=False,
            message="Ticket not found",
            errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
        )

    if ticket.ticket_status != "REFUND_PENDING":
        return ResponseEnvelope(
            success=False,
            message="Ticket is not pending refund",
            errors=[
                ErrorItem(
                    code="TICKET_NOT_REFUND_PENDING",
                    message=f"Ticket status is {ticket.ticket_status!r}; only REFUND_PENDING tickets can be confirmed.",
                )
            ],
        )

    seat: Seat | None = session.get(Seat, ticket.seat_id)
    if not seat:
        return ResponseEnvelope(
            success=False,
            message="Seat not found for ticket",
            errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat associated to ticket does not exist")],
        )

    # Enforce the configured refund propagation delay.
    # The seat's last_state_changed_at_utc_ms is set when refund_request is confirmed,
    # so it marks exactly when the refund-pending block started.
    # Change REFUND_PROPAGATION_DELAY_MINUTES in config/app_settings.py to adjust (set 0 for testing).
    if REFUND_PROPAGATION_DELAY_MINUTES > 0 and seat.last_state_changed_at_utc_ms is not None:
        elapsed_ms = utc_now_ms() - seat.last_state_changed_at_utc_ms
        required_ms = REFUND_PROPAGATION_DELAY_MINUTES * 60 * 1000
        if elapsed_ms < required_ms:
            remaining_s = (required_ms - elapsed_ms) // 1000
            return ResponseEnvelope(
                success=False,
                message="Refund confirm not yet allowed",
                errors=[
                    ErrorItem(
                        code="REFUND_DELAY_NOT_MET",
                        message=(
                            f"Refund confirm requires {REFUND_PROPAGATION_DELAY_MINUTES} minute(s) "
                            f"after refund request. {remaining_s}s remaining."
                        ),
                    )
                ],
            )

    # Apply state transitions
    seat_state_before = seat.seat_state
    ticket.ticket_status = "REFUNDED"
    seat.seat_state = "REFUNDED_AVAILABLE"
    seat.last_state_changed_at_utc_ms = utc_now_ms()
    seat.last_state_changed_by_node_id = get_current_node_id()
    seat.version = (seat.version or 0) + 1
    if ticket.flight_id:
        update_flight_seat_counters(
            session.get(Flight, ticket.flight_id), seat.seat_class, seat_state_before, "REFUNDED_AVAILABLE"
        )
    session.flush()

    # --- Eventual consistency: best-effort replication ---
    now_ms = utc_now_ms()
    request_id = f"REQ-{uuid4().hex[:12].upper()}"
    dos = get_distributed_operation_service()
    op_event = None
    try:
        op_result = dos.start_distributed_operation(
            request_id=request_id,
            operation_name="refund_confirm",
            event_type=EVENT_TYPE_TICKET_REFUNDED,
            flight_id=str(ticket.flight_id) if ticket.flight_id else "",
            seat_id=str(seat.id),
            seat_state_before=seat_state_before,
            seat_state_after="REFUNDED_AVAILABLE",
            passenger_id=str(ticket.passenger_id),
            ticket_id=str(ticket.id),
            entity_type=ENTITY_TYPE_SEAT,
            operation_started_at_ms=now_ms,
        )
        op_event = op_result.event
        dos.clear_operation_state(op_result.distributed_event_id)
    except Exception:
        # Eventual consistency — replication failure does not block local commit.
        # Create a local event object for persistence even without replication.
        op_event = dos.create_local_event(
            event_type=EVENT_TYPE_TICKET_REFUNDED,
            entity_type=ENTITY_TYPE_SEAT,
            entity_id=str(seat.id),
            flight_id=str(ticket.flight_id) if ticket.flight_id else "",
            seat_id=str(seat.id),
            operation_name="refund_confirm",
            payload_json={
                "operation": "refund_confirm",
                "seatStateBefore": seat_state_before,
                "seatStateAfter": "REFUNDED_AVAILABLE",
            },
            passenger_id=str(ticket.passenger_id),
            ticket_id=str(ticket.id),
        )

    # Always persist the local event record and commit (eventual consistency)
    persist_distributed_event(
        session,
        event_type=op_event.eventType,
        entity_type=op_event.entityType,
        entity_id=op_event.entityId,
        flight_id=op_event.flightId,
        seat_id=op_event.seatId,
        reservation_id=op_event.reservationId or "",
        ticket_id=op_event.ticketId or "",
        passenger_id=op_event.passengerId or "",
        origin_node_id=op_event.originNodeId,
        lamport_time=op_event.lamportTime,
        vector_clock=list(op_event.vectorClock),
        physical_timestamp_ms=op_event.physicalTimestamp,
        payload_json=dict(op_event.payloadJson),
        event_status="CONFIRMED",
    )

    session.commit()

    info = TicketInfo(
        id=ticket.id,
        ticketNumber=ticket.ticket_number,
        passengerId=ticket.passenger_id,
        flightId=ticket.flight_id,
        seatId=ticket.seat_id,
        ticketStatus=ticket.ticket_status,
    )

    return ResponseEnvelope(success=True, message="Refund confirmed — seat is REFUNDED_AVAILABLE", data=info)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@router.get(
    "/dashboard/summary",
    response_model=ResponseEnvelope[DashboardSummaryInfo],
)
def get_dashboard_summary(
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[DashboardSummaryInfo]:
    """Resumen operativo global."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        data = service.get_summary()
        info = DashboardSummaryInfo(**data)
        return ResponseEnvelope(success=True, message="Dashboard summary", data=info)

    from sqlalchemy import func
    from ..backend_data.models import Flight as _Flight, Seat as _Seat, Ticket as _Ticket

    total_flights = session.scalar(select(func.count(_Flight.id))) or 0
    flights_with_seats = session.scalar(
        select(func.count(_Flight.id)).where(_Flight.economy_seats_total.isnot(None))
    ) or 0

    seat_counts: dict[str, int] = {}
    rows = session.execute(
        select(_Seat.seat_state, func.count(_Seat.id)).group_by(_Seat.seat_state)
    ).all()
    for state, cnt in rows:
        seat_counts[state] = cnt

    ticket_counts: dict[str, int] = {}
    trows = session.execute(
        select(_Ticket.ticket_status, func.count(_Ticket.id)).group_by(_Ticket.ticket_status)
    ).all()
    for status, cnt in trows:
        ticket_counts[status] = cnt

    total_seats = sum(seat_counts.values())

    info = DashboardSummaryInfo(
        totalFlights=total_flights,
        flightsWithSeats=flights_with_seats,
        flightsWithoutSeats=total_flights - flights_with_seats,
        totalSeats=total_seats,
        seatsAvailable=seat_counts.get("AVAILABLE", 0),
        seatsReserved=seat_counts.get("RESERVED", 0),
        seatsSold=seat_counts.get("SOLD", 0),
        seatsRefundPending=seat_counts.get("REFUND_PENDING", 0),
        seatsRefundedAvailable=seat_counts.get("REFUNDED_AVAILABLE", 0),
        totalTickets=sum(ticket_counts.values()),
        ticketsPaid=ticket_counts.get("PAID", 0),
        ticketsRefundPending=ticket_counts.get("REFUND_PENDING", 0),
        ticketsRefunded=ticket_counts.get("REFUNDED", 0),
    )
    return ResponseEnvelope(success=True, message="Dashboard summary", data=info)
#heriberto vargas


@router.get(
    "/dashboard/flights",
    response_model=ResponseEnvelope[List[FlightDashboardInfo]],
)
def get_dashboard_flights(
    limit: int = Query(default=50, ge=1, le=200),
    only_with_seats: bool = Query(default=True, alias="onlyWithSeats"),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[List[FlightDashboardInfo]]:
    """Lista de vuelos con contadores de asientos."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        flights = service.get_flights(limit=limit)
        if only_with_seats:
            flights = [f for f in flights if (f["economySeatsTotal"] + f["firstClassSeatsTotal"]) > 0]

        items = [FlightDashboardInfo(**f) for f in flights]
        meta = ResponseMeta(total=len(items), page=None, pageSize=None)
        return ResponseEnvelope(success=True, message="Dashboard flights", data=items, meta=meta)

    from ..backend_data.models import Flight as _Flight

    stmt = select(_Flight).order_by(_Flight.scheduled_departure_utc_ms.asc())
    if only_with_seats:
        stmt = stmt.where(_Flight.economy_seats_total.isnot(None))
    stmt = stmt.limit(limit)

    flights = list(session.scalars(stmt).all())
    items = [
        FlightDashboardInfo(
            id=f.id,
            flightCode=f.flight_code,
            originAirportCode=f.origin_airport_code,
            destinationAirportCode=f.destination_airport_code,
            scheduledDepartureUtcMs=f.scheduled_departure_utc_ms,
            status=f.status,
            economySeatsTotal=f.economy_seats_total,
            firstClassSeatsTotal=f.first_class_seats_total,
            economySeatsAvailable=f.economy_seats_available,
            firstClassSeatsAvailable=f.first_class_seats_available,
            economySeatsSold=f.economy_seats_sold,
            firstClassSeatsSold=f.first_class_seats_sold,
            economySeatsReserved=f.economy_seats_reserved,
            firstClassSeatsReserved=f.first_class_seats_reserved,
        )
        for f in flights
    ]
    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Dashboard flights", data=items, meta=meta)
#heriberto vargas

@router.get(
    "/dashboard/entry-city",
    response_model=ResponseEnvelope[List[EntryCityAnalyticsItem]],
)
def get_entry_city_analytics(
    limit: int = Query(default=10, ge=1, le=100),
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[List[EntryCityAnalyticsItem]]:
    """Analytics básica por ciudad de compra (entryCity).

    Agrega eventos distribuidos que llevan `entryCity` en su payload y cuenta
    cuántas operaciones se originaron desde cada ciudad.
    """
    from sqlalchemy import text

    # Usamos SQL nativo para aprovechar operadores JSONB de PostgreSQL.
    sql = text(
        """
        SELECT payload_json->>'entryCity' AS entry_city,
               COUNT(*) AS total_operations
        FROM distributed_events
        WHERE payload_json ? 'entryCity'
        GROUP BY payload_json->>'entryCity'
        ORDER BY COUNT(*) DESC
        LIMIT :limit
        """
    )

    rows = session.execute(sql, {"limit": limit}).all()
    items = [
        EntryCityAnalyticsItem(entryCity=row.entry_city, totalOperations=row.total_operations)
        for row in rows
    ]
    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Entry-city analytics", data=items, meta=meta)


@router.get(
    "/dashboard/fleet",
    response_model=ResponseEnvelope[List[FleetAircraftInfo]],
)
def get_fleet_overview(
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[List[FleetAircraftInfo]]:
    """Resumen de flota: aviones, modelo y cantidad de vuelos asociados."""
    from sqlalchemy import func
    from ..backend_data.models import Aircraft as _Aircraft, AircraftModel as _AircraftModel, Flight as _Flight

    stmt = (
        select(
            _Aircraft.id,
            _Aircraft.registration,
            _Aircraft.fleet_id,
            _AircraftModel.code,
            _AircraftModel.model_name,
            _AircraftModel.economy_seat_count,
            _AircraftModel.first_class_seat_count,
            func.count(_Flight.id),
        )
        .join(_AircraftModel, _Aircraft.aircraft_model_id == _AircraftModel.id, isouter=True)
        .join(_Flight, _Flight.aircraft_id == _Aircraft.id, isouter=True)
        .group_by(
            _Aircraft.id,
            _Aircraft.registration,
            _Aircraft.fleet_id,
            _AircraftModel.code,
            _AircraftModel.model_name,
            _AircraftModel.economy_seat_count,
            _AircraftModel.first_class_seat_count,
        )
        .order_by(_Aircraft.registration.asc())
    )

    rows = session.execute(stmt).all()
    items: List[FleetAircraftInfo] = []
    for (
        aircraft_id,
        registration,
        fleet_id,
        model_code,
        model_name,
        economy_seat_count,
        first_class_seat_count,
        active_flights,
    ) in rows:
        items.append(
            FleetAircraftInfo(
                aircraftId=aircraft_id,
                registration=registration,
                fleetId=fleet_id,
                modelCode=model_code,
                modelName=model_name,
                economySeatCount=economy_seat_count,
                firstClassSeatCount=first_class_seat_count,
                activeFlights=active_flights or 0,
            )
        )

    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Fleet overview", data=items, meta=meta)


@router.get(
    "/dashboard/sync-metrics",
    response_model=ResponseEnvelope[SyncMetricsInfo],
)
def get_sync_metrics(
    session: Session = Depends(get_db_session),
) -> ResponseEnvelope[SyncMetricsInfo]:
    """Métricas básicas de sincronización basadas en distributed_events locales."""
    from sqlalchemy import func
    from ..backend_data.models import DistributedEvent as _DistributedEvent

    total_events = session.scalar(select(func.count(_DistributedEvent.id))) or 0
    conflict_events = session.scalar(
        select(func.count(_DistributedEvent.id)).where(_DistributedEvent.conflict_flag.is_(True))
    ) or 0
    last_ts = session.scalar(select(func.max(_DistributedEvent.physical_timestamp_ms)))

    info = SyncMetricsInfo(
        totalEvents=total_events,
        conflictEvents=conflict_events,
        lastEventPhysicalTimestampMs=last_ts,
    )
    return ResponseEnvelope(success=True, message="Sync metrics", data=info)


# ---------------------------------------------------------------------------
# Ticket receipt (comprobante)
# ---------------------------------------------------------------------------

@router.get(
    "/tickets/{ticket_id}/receipt",
    response_model=ResponseEnvelope[TicketReceiptInfo],
)
def get_ticket_receipt(
    ticket_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[TicketReceiptInfo]:
    """Comprobante de ticket con datos del pasajero, vuelo y asiento."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoTicketReceiptService()
        result = service.get_receipt(str(ticket_id))
        if result is None:
            return ResponseEnvelope(
                success=False,
                message="Ticket not found",
                errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
            )

        ticket = result["ticket"]
        passenger = result["passenger"]
        flight = result["flight"]
        seat = result["seat"]

        info = TicketReceiptInfo(
            ticketId=ticket["_id"],
            ticketNumber=ticket.get("ticketNumber"),
            ticketStatus=ticket.get("ticketStatus"),
            issuedAtUtcMs=ticket.get("issuedAtUtcMs"),
            pricePaid=ticket.get("pricePaid", 0),
            passengerId=passenger["_id"] if passenger else None,
            passportNumber=passenger.get("passportNumber") if passenger else None,
            fullName=passenger.get("fullName") if passenger else None,
            email=passenger.get("email") if passenger else None,
            flightId=flight["_id"] if flight else None,
            flightCode=flight.get("flightCode") if flight else None,
            originAirportCode=flight.get("originAirportCode") if flight else None,
            destinationAirportCode=flight.get("destinationAirportCode") if flight else None,
            scheduledDepartureUtcMs=flight.get("scheduledDepartureDateTimeUtcMs") if flight else None,
            seatNumber=seat.get("seatNumber") if seat else None,
            seatClass=seat.get("seatClass") if seat else None,
            seatState=seat.get("seatState") if seat else None,
        )
        return ResponseEnvelope(success=True, message="Ticket receipt", data=info)

    ticket: Ticket | None = session.get(Ticket, ticket_id)
    if not ticket:
        return ResponseEnvelope(
            success=False,
            message="Ticket not found",
            errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
        )

    passenger: Passenger | None = session.get(Passenger, ticket.passenger_id)
    if not passenger:
        return ResponseEnvelope(
            success=False,
            message="Passenger not found for ticket",
            errors=[ErrorItem(code="PASSENGER_NOT_FOUND", message="Passenger record missing")],
        )

    flight: Flight | None = session.get(Flight, ticket.flight_id) if ticket.flight_id else None
    seat: Seat | None = session.get(Seat, ticket.seat_id) if ticket.seat_id else None

    info = TicketReceiptInfo(
        ticketId=ticket.id,
        ticketNumber=ticket.ticket_number,
        ticketStatus=ticket.ticket_status,
        issuedAtUtcMs=ticket.issued_at_utc_ms,
        pricePaid=ticket.price_paid,
        passengerId=passenger.id,
        passportNumber=passenger.passport_number,
        fullName=passenger.full_name,
        email=passenger.email,
        flightId=flight.id if flight else None,
        flightCode=flight.flight_code if flight else None,
        originAirportCode=flight.origin_airport_code if flight else None,
        destinationAirportCode=flight.destination_airport_code if flight else None,
        scheduledDepartureUtcMs=flight.scheduled_departure_utc_ms if flight else None,
        seatNumber=seat.seat_number if seat else None,
        seatClass=seat.seat_class if seat else None,
        seatState=seat.seat_state if seat else None,
    )
    return ResponseEnvelope(success=True, message="Ticket receipt", data=info)


# ---------------------------------------------------------------------------
# Ticket cancellation
# ---------------------------------------------------------------------------

@router.post(
    "/tickets/{ticket_id}/cancel",
    response_model=ResponseEnvelope[TicketInfo],
)
def cancel_ticket(
    ticket_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[TicketInfo]:
    """Cancelar un ticket PAID.
    
    Reglas:
    - El ticket debe estar en estado PAID.
    - El asiento asociado debe estar en estado SOLD.
    - Operación de fuerte consistencia: requiere confirmación distribuida.
    - Resultado: ticket → CANCELLED, asiento → AVAILABLE.
    """
    
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoTicketService()
        result, error_code = service.cancel_ticket(
            ticket_id=str(ticket_id),
        )

        if error_code == "TICKET_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Ticket not found",
                errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
            )

        if error_code == "TICKET_NOT_PAID":
            return ResponseEnvelope(
                success=False,
                message="Ticket is not eligible for cancellation",
                errors=[
                    ErrorItem(
                        code="TICKET_NOT_PAID",
                        message="Only PAID tickets can be cancelled.",
                    )
                ],
            )

        if error_code == "SEAT_NOT_FOUND":
            return ResponseEnvelope(
                success=False,
                message="Seat not found for ticket",
                errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat associated to ticket does not exist")],
            )

        ticket = result["ticket"]

        info = TicketInfo(
            id=ticket["_id"],
            ticketNumber=ticket["ticketNumber"],
            passengerId=ticket["passengerId"],
            flightId=ticket["flightId"],
            seatId=ticket["seatId"],
            ticketStatus=ticket["ticketStatus"],
        )

        return ResponseEnvelope(success=True, message="Ticket cancelled", data=info)

    ticket: Ticket | None = session.get(Ticket, ticket_id)
    if not ticket:
        return ResponseEnvelope(
            success=False,
            message="Ticket not found",
            errors=[ErrorItem(code="TICKET_NOT_FOUND", message="Ticket does not exist")],
        )

    if ticket.ticket_status != "PAID":
        return ResponseEnvelope(
            success=False,
            message="Ticket is not eligible for cancellation",
            errors=[
                ErrorItem(
                    code="TICKET_NOT_PAID",
                    message=f"Ticket status is {ticket.ticket_status!r}; only PAID tickets can be cancelled.",
                )
            ],
        )

    seat: Seat | None = session.get(Seat, ticket.seat_id)
    if not seat:
        return ResponseEnvelope(
            success=False,
            message="Seat not found for ticket",
            errors=[ErrorItem(code="SEAT_NOT_FOUND", message="Seat associated to ticket does not exist")],
        )

    # Provisional state changes
    seat_state_before = seat.seat_state
    ticket.ticket_status = "CANCELLED"
    seat.seat_state = "AVAILABLE"
    session.flush()

    # --- Distributed validation (strong consistency) ---
    now_ms = utc_now_ms()
    request_id = f"REQ-{uuid4().hex[:12].upper()}"
    dos = get_distributed_operation_service()
    try:
        op_result = dos.start_distributed_operation(
            request_id=request_id,
            operation_name="cancel_ticket",
            event_type="TICKET_CANCELLED",
            flight_id=str(ticket.flight_id) if ticket.flight_id else "",
            seat_id=str(seat.id),
            seat_state_before=seat_state_before,
            seat_state_after="AVAILABLE",
            passenger_id=str(ticket.passenger_id),
            ticket_id=str(ticket.id),
            entity_type=ENTITY_TYPE_SEAT,
            operation_started_at_ms=now_ms,
        )
    except (DistributedTimeoutError, DistributedOperationAbortError) as exc:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Distributed operation failed before replication",
            errors=[ErrorItem(code="DISTRIBUTED_TIMEOUT", message=str(exc))],
        )

    if op_result.reverted:
        session.rollback()
        return ResponseEnvelope(
            success=False,
            message="Ticket cancellation rejected: replication could not reach all nodes",
            errors=[ErrorItem(code="DISTRIBUTED_REPLICATION_FAILED", message=op_result.message)],
        )

    final = dos.finalize_distributed_operation(
        request_id=request_id,
        event=op_result.event,
        operation_name="cancel_ticket",
        operation_started_at_ms=now_ms,
        wait_for_peer_acks=True,
    )

    if not final.confirmed:
        session.rollback()
        dos.clear_operation_state(op_result.distributed_event_id)
        return ResponseEnvelope(
            success=False,
            message="Ticket cancellation could not be confirmed across nodes",
            errors=[ErrorItem(code="DISTRIBUTED_NOT_CONFIRMED", message=final.message)],
        )

    # Confirmed — update seat audit fields and persist distributed event
    seat.last_state_changed_at_utc_ms = now_ms
    seat.last_state_changed_by_node_id = get_current_node_id()
    seat.version = (seat.version or 0) + 1
    if ticket.flight_id:
        update_flight_seat_counters(
            session.get(Flight, ticket.flight_id), seat.seat_class, seat_state_before, "AVAILABLE"
        )

    persist_distributed_event(
        session,
        event_type=op_result.event.eventType,
        entity_type=op_result.event.entityType,
        entity_id=op_result.event.entityId,
        flight_id=op_result.event.flightId,
        seat_id=op_result.event.seatId,
        reservation_id=op_result.event.reservationId or "",
        ticket_id=op_result.event.ticketId or "",
        passenger_id=op_result.event.passengerId or "",
        origin_node_id=op_result.event.originNodeId,
        lamport_time=op_result.event.lamportTime,
        vector_clock=list(op_result.event.vectorClock),
        physical_timestamp_ms=op_result.event.physicalTimestamp,
        payload_json=dict(op_result.event.payloadJson),
        event_status="CONFIRMED",
    )

    session.commit()
    dos.clear_operation_state(op_result.distributed_event_id)

    info = TicketInfo(
        id=ticket.id,
        ticketNumber=ticket.ticket_number,
        passengerId=ticket.passenger_id,
        flightId=ticket.flight_id,
        seatId=ticket.seat_id,
        ticketStatus=ticket.ticket_status,
    )

    return ResponseEnvelope(success=True, message="Ticket cancelled", data=info)


# ---------------------------------------------------------------------------
# Ticket PDF generation
# ---------------------------------------------------------------------------

@router.get(
    "/tickets/{ticket_id}/pdf",
    response_class=None,
)
def generate_ticket_pdf(
    ticket_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
):
    """Generar PDF de un ticket.
    
    Retorna el PDF como descarga con headers apropiados.
    """
    from io import BytesIO
    from fastapi.responses import StreamingResponse
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch, mm
    
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoTicketReceiptService()
        result = service.get_receipt(str(ticket_id))
        if result is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
        
        ticket = result["ticket"]
        passenger = result["passenger"]
        flight = result["flight"]
        seat = result["seat"]
        
        ticket_number = ticket.get("ticketNumber", "N/A")
        passenger_name = passenger.get("fullName", "N/A") if passenger else "N/A"
        passenger_email = passenger.get("email", "N/A") if passenger else "N/A"
        passport_number = passenger.get("passportNumber", "N/A") if passenger else "N/A"
        flight_code = flight.get("flightCode", "N/A") if flight else "N/A"
        origin = flight.get("originAirportCode", "N/A") if flight else "N/A"
        destination = flight.get("destinationAirportCode", "N/A") if flight else "N/A"
        scheduled_departure_ms = flight.get("scheduledDepartureDateTimeUtcMs") or flight.get("scheduledDepartureUtcMs") if flight else None
        stopovers_raw = flight.get("stopoverAirports") if flight else None
        is_direct_flight = flight.get("isDirect", True) if flight else True
        seat_number = seat.get("seatNumber", "N/A") if seat else "N/A"
        price = ticket.get("pricePaid", 0)
        ticket_status = ticket.get("ticketStatus", "N/A")
        issued_at_ms = ticket.get("issuedAtUtcMs")
    else:
        ticket: Ticket | None = session.get(Ticket, ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found")

        passenger: Passenger | None = session.get(Passenger, ticket.passenger_id)
        flight: Flight | None = session.get(Flight, ticket.flight_id) if ticket.flight_id else None
        seat: Seat | None = session.get(Seat, ticket.seat_id) if ticket.seat_id else None

        ticket_number = ticket.ticket_number or "N/A"
        passenger_name = passenger.full_name if passenger else "N/A"
        passenger_email = passenger.email if passenger else "N/A"
        passport_number = passenger.passport_number if passenger else "N/A"
        flight_code = flight.flight_code if flight else "N/A"
        origin = flight.origin_airport_code if flight else "N/A"
        destination = flight.destination_airport_code if flight else "N/A"
        scheduled_departure_ms = flight.scheduled_departure_utc_ms if flight else None
        stopovers_raw = flight.stopover_airports if flight else None
        is_direct_flight = flight.is_direct if flight else True
        seat_number = seat.seat_number if seat else "N/A"
        price = ticket.price_paid or 0
        ticket_status = ticket.ticket_status
        issued_at_ms = ticket.issued_at_utc_ms

    from datetime import datetime, timezone

    # Create PDF
    pdf_buffer = BytesIO()
    doc = SimpleDocTemplate(pdf_buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    elements = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=26,
        textColor=colors.HexColor('#1B2A47'),
        leading=30,
        spaceAfter=0,
        alignment=0,
    )
    sub_label_style = ParagraphStyle(
        'SubLabel',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#7F8C8D'),
        spaceAfter=2,
        leading=12,
    )
    normal_value_style = ParagraphStyle(
        'NormalValue',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.HexColor('#0F1723'),
        leading=14,
    )
    bold_value_style = ParagraphStyle(
        'BoldValue',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#0F1723'),
        leading=14,
        spaceAfter=4,
        fontName='Helvetica-Bold',
    )
    section_title_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#1B2A47'),
        leading=14,
        spaceAfter=8,
        fontName='Helvetica-Bold',
    )
    label_style = ParagraphStyle(
        'Label',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#34495E'),
        leading=12,
    )
    value_style = ParagraphStyle(
        'Value',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.HexColor('#1B2A47'),
        leading=14,
    )
    small_style = ParagraphStyle(
        'Small',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#7F8C8D'),
        leading=11,
    )
    badge_style = ParagraphStyle(
        'Badge',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.white,
        alignment=1,
        leading=12,
        fontName='Helvetica-Bold',
    )

    departure_text = 'N/A'
    if scheduled_departure_ms is not None:
        departure_dt = datetime.fromtimestamp(scheduled_departure_ms / 1000.0, tz=timezone.utc)
        departure_text = departure_dt.strftime('%d %b %Y, %H:%M UTC')
    elif issued_at_ms is not None:
        departure_text = datetime.fromtimestamp(issued_at_ms / 1000.0, tz=timezone.utc).strftime('%d %b %Y, %H:%M UTC')

    stopovers = None
    is_direct = True
    if stopovers_raw:
        is_direct = bool(is_direct_flight)
        stopovers = stopovers_raw if isinstance(stopovers_raw, str) else ', '.join(stopovers_raw)

    header_style = ParagraphStyle(
        'Header',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1B2A47'),
        leading=28,
        spaceAfter=0,
        alignment=0,
        fontName='Helvetica-Bold',
    )
    ticket_number_style = ParagraphStyle(
        'TicketNumber',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#34495E'),
        alignment=2,
        leading=12,
        fontName='Helvetica-Bold',
    )
    left_label_style = ParagraphStyle(
        'LeftLabel',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.white,
        leading=15,
        fontName='Helvetica-Bold',
    )
    right_value_style = ParagraphStyle(
        'RightValue',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#1B2A47'),
        leading=16,
    )
    right_value_bold_style = ParagraphStyle(
        'RightValueBold',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#1B2A47'),
        leading=16,
        fontName='Helvetica-Bold',
    )

    header_data = [
        [
            Paragraph('✈️ AEROLÍNEAS<br/>RAFAEL PABÓN', header_style),
            Paragraph(
                '<para alignment=right>'
                '<font size=9 color="#34495E"><b>NÚMERO DE BOLETO:</b></font><br/>'
                f'<font size=14 color="#3498DB">{ticket_number}</font>'
                '</para>',
                ticket_number_style,
            ),
        ],
    ]
    header_table = Table(header_data, colWidths=[4.5 * inch, 1.8 * inch])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 0.08 * inch))

    separator = Table([['✂', '']], colWidths=[4.5 * inch, 1.8 * inch])
    separator.setStyle(TableStyle([
        ('LINEABOVE', (0, 0), (-1, -1), 1.5, colors.HexColor('#3498DB')),
        ('TEXTCOLOR', (0, 0), (0, 0), colors.HexColor('#3498DB')),
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
    ]))
    elements.append(separator)
    elements.append(Spacer(1, 0.16 * inch))

    passenger_rows = [
        [Paragraph('<b>Pasajero</b>', left_label_style), Paragraph(passenger_name, right_value_style)],
        [Paragraph('<b>Email</b>', left_label_style), Paragraph(passenger_email, right_value_style)],
        [Paragraph('<b>Pasaporte</b>', left_label_style), Paragraph(passport_number, right_value_style)],
        [Paragraph('<b>Estado</b>', left_label_style), Paragraph(ticket_status, right_value_style)],
    ]
    passenger_table = Table(passenger_rows, colWidths=[1.8 * inch, 4.5 * inch])
    passenger_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#3498DB')),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#2C3E50')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#2C3E50')),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(passenger_table)
    elements.append(Spacer(1, 0.12 * inch))

    flight_rows = [
        [Paragraph('<b>Vuelo</b>', left_label_style), Paragraph(flight_code or 'N/A', right_value_style)],
        [Paragraph('<b>Origen</b>', left_label_style), Paragraph(origin, right_value_style)],
        [Paragraph('<b>Destino</b>', left_label_style), Paragraph(destination, right_value_style)],
        [Paragraph('<b>Salida</b>', left_label_style), Paragraph(departure_text, right_value_style)],
        [Paragraph('<b>Asiento</b>', left_label_style), Paragraph(seat_number or 'N/A', right_value_style)],
        [Paragraph('<b>Tarifa</b>', left_label_style), Paragraph(f'${price}', right_value_style)],
    ]
    flight_table = Table(flight_rows, colWidths=[1.8 * inch, 4.5 * inch])
    flight_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#2ECC71')),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#2C3E50')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#2C3E50')),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(flight_table)
    elements.append(Spacer(1, 0.16 * inch))

    bottom_rows = [
        [Paragraph('<b>Emitido el</b>', left_label_style), Paragraph(departure_text, right_value_style)],
    ]
    bottom_table = Table(bottom_rows, colWidths=[1.8 * inch, 4.5 * inch])
    bottom_table.setStyle(TableStyle([
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LINEABOVE', (0, 0), (-1, -1), 0.5, colors.HexColor('#D8E3EC')),
    ]))
    elements.append(bottom_table)
    elements.append(Spacer(1, 0.26 * inch))

    qr_token = _build_ticket_verifiable_credential(
        cfg=cfg,
        ticket_id=str(ticket_id),
        ticket_number=ticket_number,
        passenger_name=passenger_name,
        passenger_email=passenger_email,
        passport_number=passport_number,
        flight_code=flight_code,
        origin=origin,
        destination=destination,
        departure_utc_ms=scheduled_departure_ms or issued_at_ms,
        seat_number=seat_number,
        price=price,
        ticket_status=ticket_status,
    )
    qr_value = qr_token
    qr_code = QrCodeWidget(qr_value)
    qr_code.barWidth = 1.7 * mm
    qr_code.barHeight = 1.7 * mm
    qr_drawing = Drawing(1.7 * inch, 1.7 * inch)
    qr_drawing.add(qr_code)

    qr_table = Table([
        [Paragraph('<b>Verifiable Credential</b>', right_value_bold_style), qr_drawing],
        [Paragraph('Escanea este código para cargar tu pase como credencial verificable en wallet.', small_style), ''],
    ], colWidths=[4.5 * inch, 1.8 * inch])
    qr_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#D9E2EC')),
    ]))
    elements.append(qr_table)
    elements.append(Spacer(1, 0.2 * inch))

    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#7F8C8D'),
        alignment=1,
    )
    elements.append(Paragraph('Gracias por viajar con nosotros', footer_style))

    # Build PDF
    doc.build(elements)
    pdf_buffer.seek(0)

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=ticket_{ticket_number}.pdf"}
    )
#heriberto vargas


@router.get("/health")
def health() -> dict:
    cfg = get_config()
    out: dict = {
        "nodeId": cfg.node_id,
        "postgres": None,
        "mongo": False,
        "publicRoutesLoaded": True,
        "internalRoutesLoaded": True,
    }

    factory = get_session_factory()
    if factory is None:
        out["postgres"] = None
    else:
        try:
            with factory() as s:
                s.execute(text("SELECT 1"))
            out["postgres"] = True
        except Exception as e:
            out["postgres"] = False
            out["postgresError"] = str(e)

    try:
        mongo_client().admin.command("ping")
        out["mongo"] = True
    except Exception as e:
        out["mongo"] = False
        out["mongoError"] = str(e)

    return out
