"""Routers públicos de negocio (Persona 2)."""

from __future__ import annotations

from typing import List
from uuid import UUID, NAMESPACE_DNS, uuid4, uuid5
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, create_engine, func, or_, select, text
from sqlalchemy.orm import Session

from .schemas import (
    DashboardTicketItem,
    DashboardSummaryInfo,
    EntryCityAnalyticsItem,
    ErrorItem,
    FlightStatusBreakdownItem,
    FlightDashboardInfo,
    FlightDetail,
    FlightEnsureCreate,
    FlightEnsureInfo,
    FlightSummary,
    InputsOverviewInfo,
    MatrixRouteItem,
    NodeDatabaseStatusInfo,
    OptimalRoutesInfo,
    PassengerCreate,
    PassengerInfo,
    ReservationCreate,
    ReservationInfo,
    ResponseEnvelope,
    ResponseMeta,
    RouteSegmentInfo,
    RouteVariantInfo,
    SeatAssignmentInfo,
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
from ..backend_data.database import get_session_factory, get_optional_db_session
from ..backend_data.models import Flight, Passenger, Reservation, RouteEdge, Seat, Ticket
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
    DEFAULT_ECONOMY_ROWS,
    DEFAULT_FIRST_CLASS_ROWS,
    DEFAULT_SEATS_PER_ROW,
    REFUND_PROPAGATION_DELAY_MINUTES,
    ROUTE_PRIMARY_CRITERION,
    ROUTE_SECONDARY_CRITERION,
)
from ..backend_data.mongo_seed import COLL_FLIGHTS, COLL_SEATS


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
    travel_date: str | None = Query(default=None, alias="travelDate", description="Fecha de viaje (YYYY-MM-DD)"),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[list[FlightSummary]]:
    """Búsqueda simple de vuelos por origen/destino.

    Para la práctica se filtra únicamente por códigos de aeropuerto y se limita
    el número de resultados para evitar respuestas enormes.
    """

    cfg = get_config()

    day_start_ms: int | None = None
    day_end_ms: int | None = None
    if travel_date:
        try:
            travel_day = datetime.fromisoformat(travel_date).date()
        except ValueError:
            return ResponseEnvelope(
                success=False,
                message="Invalid travel date",
                errors=[ErrorItem(code="INVALID_TRAVEL_DATE", message="travelDate must be ISO format YYYY-MM-DD")],
            )
        day_start = datetime(travel_day.year, travel_day.month, travel_day.day, 0, 0, 0, tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        day_start_ms = int(day_start.timestamp() * 1000)
        day_end_ms = int(day_end.timestamp() * 1000)

    if cfg.node_id == "NODE_3":
        service = MongoFlightService()
        flights = service.search_flights(
            origin=origin,
            destination=destination,
            limit=limit,
            day_start_ms=day_start_ms,
            day_end_ms=day_end_ms,
        )

        items: list[FlightSummary] = [
            FlightSummary(
                id=str(f["_id"]),
                flightCode=f.get("flightCode", ""),
                originAirportCode=f.get("originAirportCode", ""),
                destinationAirportCode=f.get("destinationAirportCode", ""),
                scheduledDepartureUtcMs=f.get("scheduledDepartureDateTimeUtcMs", 0),
                status=f.get("status", ""),
            )
            for f in flights
        ]
    else:
        service = FlightService(session)
        flights = service.search_flights(
            origin=origin,
            destination=destination,
            limit=limit,
            day_start_ms=day_start_ms,
            day_end_ms=day_end_ms,
        )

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


@router.post(
    "/flights/ensure-operational",
    response_model=ResponseEnvelope[FlightEnsureInfo],
)
def ensure_operational_flight(
    payload: FlightEnsureCreate,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[FlightEnsureInfo]:
    """Create an operational synthetic flight + seats for a route/date if missing.

    Idempotency key: origin + destination + travelDate (UTC date string).
    """

    origin = payload.origin_airport_code.strip().upper()
    destination = payload.destination_airport_code.strip().upper()
    if not origin or not destination:
        return ResponseEnvelope(
            success=False,
            message="Invalid route",
            errors=[ErrorItem(code="INVALID_ROUTE", message="originAirportCode and destinationAirportCode are required")],
        )
    if origin == destination:
        return ResponseEnvelope(
            success=False,
            message="Invalid route",
            errors=[ErrorItem(code="INVALID_ROUTE", message="originAirportCode and destinationAirportCode must differ")],
        )

    try:
        travel_day = datetime.fromisoformat(payload.travel_date).date()
    except ValueError:
        return ResponseEnvelope(
            success=False,
            message="Invalid travel date",
            errors=[ErrorItem(code="INVALID_TRAVEL_DATE", message="travelDate must be ISO format YYYY-MM-DD")],
        )

    # Default deterministic departure time for synthetic flights.
    scheduled_dt = datetime(travel_day.year, travel_day.month, travel_day.day, 12, 0, 0, tzinfo=timezone.utc)
    now_utc = datetime.now(timezone.utc)
    if travel_day == now_utc.date() and scheduled_dt <= now_utc:
        # For same-day generation, keep it in the near future to avoid being filtered as past.
        scheduled_dt = now_utc.replace(second=0, microsecond=0) + timedelta(minutes=15)
    scheduled_ms = int(scheduled_dt.timestamp() * 1000)

    flight_key = f"AUTO|{origin}|{destination}|{travel_day.isoformat()}"
    flight_uuid = uuid5(NAMESPACE_DNS, flight_key)
    flight_code = f"AUTO-{origin}{destination}-{travel_day.strftime('%Y%m%d')}"

    seat_labels: list[tuple[str, str]] = []
    for row in range(1, DEFAULT_ECONOMY_ROWS + 1):
        for col in range(DEFAULT_SEATS_PER_ROW):
            seat_labels.append((f"{row}{chr(ord('A') + col)}", "ECONOMY"))
    base = DEFAULT_ECONOMY_ROWS
    for row in range(1, DEFAULT_FIRST_CLASS_ROWS + 1):
        for col in range(DEFAULT_SEATS_PER_ROW):
            seat_labels.append((f"{base + row}{chr(ord('A') + col)}", "FIRST"))

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        db = MongoFlightService().db
        existing = db[COLL_FLIGHTS].find_one({"_id": str(flight_uuid)})
        if existing:
            info = FlightEnsureInfo(
                flightId=UUID(existing["_id"]),
                flightCode=existing.get("flightCode", flight_code),
                created=False,
                seatsCreated=0,
                scheduledDepartureUtcMs=int(existing.get("scheduledDepartureDateTimeUtcMs", scheduled_ms) or scheduled_ms),
            )
            return ResponseEnvelope(success=True, message="Operational flight already exists", data=info)

        eco_total = sum(1 for _, cls in seat_labels if cls == "ECONOMY")
        fst_total = sum(1 for _, cls in seat_labels if cls == "FIRST")

        db[COLL_FLIGHTS].insert_one(
            {
                "_id": str(flight_uuid),
                "flightCode": flight_code,
                "scheduledDepartureDateTimeUtcMs": scheduled_ms,
                "originAirportCode": origin,
                "destinationAirportCode": destination,
                "status": "SCHEDULED",
                "aircraftRegistration": None,
                "aircraftFleetId": "AUTO",
                "economySeatsTotal": eco_total,
                "firstClassSeatsTotal": fst_total,
                "economySeatsAvailable": eco_total,
                "firstClassSeatsAvailable": fst_total,
                "economySeatsSold": 0,
                "firstClassSeatsSold": 0,
                "economySeatsReserved": 0,
                "firstClassSeatsReserved": 0,
            }
        )

        seat_docs = []
        for seat_number, seat_class in seat_labels:
            seat_uuid = uuid5(NAMESPACE_DNS, f"SEAT|{flight_key}|{seat_number}")
            seat_docs.append(
                {
                    "_id": str(seat_uuid),
                    "flightId": str(flight_uuid),
                    "seatNumber": seat_number,
                    "seatClass": seat_class,
                    "seatState": "AVAILABLE",
                    "version": 0,
                }
            )
        if seat_docs:
            db[COLL_SEATS].insert_many(seat_docs)

        info = FlightEnsureInfo(
            flightId=flight_uuid,
            flightCode=flight_code,
            created=True,
            seatsCreated=len(seat_docs),
            scheduledDepartureUtcMs=scheduled_ms,
        )
        return ResponseEnvelope(success=True, message="Operational flight created", data=info)

    existing_pg = session.get(Flight, flight_uuid)
    if existing_pg is not None:
        info = FlightEnsureInfo(
            flightId=existing_pg.id,
            flightCode=existing_pg.flight_code,
            created=False,
            seatsCreated=0,
            scheduledDepartureUtcMs=existing_pg.scheduled_departure_utc_ms,
        )
        return ResponseEnvelope(success=True, message="Operational flight already exists", data=info)

    eco_total = sum(1 for _, cls in seat_labels if cls == "ECONOMY")
    fst_total = sum(1 for _, cls in seat_labels if cls == "FIRST")

    flight = Flight(
        id=flight_uuid,
        flight_code=flight_code,
        scheduled_departure_utc_ms=scheduled_ms,
        actual_departure_utc_ms=None,
        origin_airport_code=origin,
        destination_airport_code=destination,
        status="SCHEDULED",
        aircraft_id=None,
        aircraft_registration=None,
        aircraft_fleet_id="AUTO",
        economy_seats_total=eco_total,
        first_class_seats_total=fst_total,
        economy_seats_available=eco_total,
        first_class_seats_available=fst_total,
        economy_seats_sold=0,
        first_class_seats_sold=0,
        economy_seats_reserved=0,
        first_class_seats_reserved=0,
    )
    session.add(flight)

    seats_to_add: list[Seat] = []
    for seat_number, seat_class in seat_labels:
        seat_uuid = uuid5(NAMESPACE_DNS, f"SEAT|{flight_key}|{seat_number}")
        seats_to_add.append(
            Seat(
                id=seat_uuid,
                flight_id=flight_uuid,
                seat_number=seat_number,
                seat_class=seat_class,
                seat_state="AVAILABLE",
                version=0,
            )
        )
    session.add_all(seats_to_add)
    session.commit()

    info = FlightEnsureInfo(
        flightId=flight_uuid,
        flightCode=flight_code,
        created=True,
        seatsCreated=len(seats_to_add),
        scheduledDepartureUtcMs=scheduled_ms,
    )
    return ResponseEnvelope(success=True, message="Operational flight created", data=info)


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
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[ReservationInfo]:
    """Crear una reserva de asiento.

    Reglas básicas:
    - El vuelo debe existir.
    - El asiento debe existir para ese vuelo.
    - El asiento debe estar en estado AVAILABLE.
    - Si el pasajero no existe, se crea por pasaporte.
    """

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


@router.get(
    "/flights/{flight_id}/seat-assignments",
    response_model=ResponseEnvelope[list[SeatAssignmentInfo]],
)
def list_seat_assignments_for_flight(
    flight_id: UUID,
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[list[SeatAssignmentInfo]]:
    """List seat owner details for RESERVED/SOLD/REFUND seats in a flight."""

    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoFlightPassengerService()
        assignments = service.list_seat_assignments_for_flight(str(flight_id))
        items = [SeatAssignmentInfo(**a) for a in assignments]
        meta = ResponseMeta(total=len(items), page=None, pageSize=None)
        return ResponseEnvelope(success=True, message="Flight seat assignments", data=items, meta=meta)

    flight: Flight | None = session.get(Flight, flight_id)
    if not flight:
        raise HTTPException(status_code=404, detail="Flight not found")

    seats = list(session.scalars(select(Seat).where(Seat.flight_id == flight_id)).all())
    reservations = list(
        session.scalars(
            select(Reservation).where(
                Reservation.flight_id == flight_id,
                Reservation.reservation_status == "ACTIVE",
            )
        ).all()
    )
    tickets = list(
        session.scalars(
            select(Ticket).where(
                Ticket.flight_id == flight_id,
                Ticket.ticket_status.in_(["PAID", "REFUND_PENDING", "REFUNDED"]),
            )
        ).all()
    )

    seat_by_id: dict[UUID, Seat] = {s.id: s for s in seats}
    passenger_ids = {r.passenger_id for r in reservations} | {t.passenger_id for t in tickets}
    passengers = list(session.scalars(select(Passenger).where(Passenger.id.in_(list(passenger_ids)))).all()) if passenger_ids else []
    passenger_by_id: dict[UUID, Passenger] = {p.id: p for p in passengers}

    by_seat: dict[UUID, SeatAssignmentInfo] = {}

    for reservation in reservations:
        seat = seat_by_id.get(reservation.seat_id)
        passenger = passenger_by_id.get(reservation.passenger_id)
        if seat is None:
            continue
        by_seat[seat.id] = SeatAssignmentInfo(
            seatId=seat.id,
            seatNumber=seat.seat_number,
            seatState=seat.seat_state,
            assignmentType="RESERVATION",
            assignmentStatus=reservation.reservation_status,
            reservationId=reservation.id,
            ticketId=None,
            ticketNumber=None,
            passengerId=passenger.id if passenger else None,
            passportNumber=passenger.passport_number if passenger else None,
            fullName=passenger.full_name if passenger else None,
            email=passenger.email if passenger else None,
        )

    for ticket in tickets:
        seat = seat_by_id.get(ticket.seat_id)
        passenger = passenger_by_id.get(ticket.passenger_id)
        if seat is None:
            continue
        by_seat[seat.id] = SeatAssignmentInfo(
            seatId=seat.id,
            seatNumber=seat.seat_number,
            seatState=seat.seat_state,
            assignmentType="TICKET",
            assignmentStatus=ticket.ticket_status,
            reservationId=None,
            ticketId=ticket.id,
            ticketNumber=ticket.ticket_number,
            passengerId=passenger.id if passenger else None,
            passportNumber=passenger.passport_number if passenger else None,
            fullName=passenger.full_name if passenger else None,
            email=passenger.email if passenger else None,
        )

    items = sorted(list(by_seat.values()), key=lambda i: i.seat_number)
    meta = ResponseMeta(total=len(items), page=None, pageSize=None)
    return ResponseEnvelope(success=True, message="Flight seat assignments", data=items, meta=meta)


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
    "/dashboard/status-breakdown",
    response_model=ResponseEnvelope[List[FlightStatusBreakdownItem]],
)
def get_dashboard_status_breakdown(
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[List[FlightStatusBreakdownItem]]:
    """Distribucion global de estados de vuelo (sobre todo el dataset)."""
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        rows = service.get_status_breakdown()
        items = [FlightStatusBreakdownItem(**r) for r in rows]
        return ResponseEnvelope(success=True, message="Dashboard status breakdown", data=items)

    from ..backend_data.models import Flight as _Flight

    rows = session.execute(
        select(_Flight.status, func.count(_Flight.id)).group_by(_Flight.status).order_by(func.count(_Flight.id).desc())
    ).all()
    items = [
        FlightStatusBreakdownItem(status=str(status or "UNKNOWN"), total=int(total or 0))
        for status, total in rows
    ]
    return ResponseEnvelope(success=True, message="Dashboard status breakdown", data=items)


@router.get(
    "/dashboard/tickets",
    response_model=ResponseEnvelope[List[DashboardTicketItem]],
)
def get_dashboard_tickets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, alias="pageSize", ge=1, le=200),
    status: str | None = Query(default=None),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[List[DashboardTicketItem]]:
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        rows, total = service.get_tickets_page(page=page, page_size=page_size, status=status)
        items = [DashboardTicketItem(**row) for row in rows]
        meta = ResponseMeta(total=total, page=page, pageSize=page_size)
        return ResponseEnvelope(success=True, message="Dashboard tickets", data=items, meta=meta)

    ticket_query = select(Ticket).order_by(Ticket.issued_at_utc_ms.desc().nullslast(), Ticket.id.desc())
    count_query = select(func.count(Ticket.id))

    if status:
        ticket_query = ticket_query.where(Ticket.ticket_status == status)
        count_query = count_query.where(Ticket.ticket_status == status)

    total = session.scalar(count_query) or 0
    offset = (page - 1) * page_size
    tickets = list(session.scalars(ticket_query.offset(offset).limit(page_size)).all())

    passenger_ids = [t.passenger_id for t in tickets]
    flight_ids = [t.flight_id for t in tickets if t.flight_id is not None]
    seat_ids = [t.seat_id for t in tickets if t.seat_id is not None]

    passengers = list(session.scalars(select(Passenger).where(Passenger.id.in_(passenger_ids))).all()) if passenger_ids else []
    flights = list(session.scalars(select(Flight).where(Flight.id.in_(flight_ids))).all()) if flight_ids else []
    seats = list(session.scalars(select(Seat).where(Seat.id.in_(seat_ids))).all()) if seat_ids else []

    passenger_by_id = {p.id: p for p in passengers}
    flight_by_id = {f.id: f for f in flights}
    seat_by_id = {s.id: s for s in seats}

    items: list[DashboardTicketItem] = []
    for ticket in tickets:
        passenger = passenger_by_id.get(ticket.passenger_id)
        flight = flight_by_id.get(ticket.flight_id) if ticket.flight_id else None
        seat = seat_by_id.get(ticket.seat_id) if ticket.seat_id else None

        items.append(
            DashboardTicketItem(
                ticketId=ticket.id,
                ticketNumber=ticket.ticket_number,
                ticketStatus=ticket.ticket_status,
                issuedAtUtcMs=ticket.issued_at_utc_ms,
                pricePaid=ticket.price_paid,
                flightId=ticket.flight_id,
                flightCode=flight.flight_code if flight else None,
                seatNumber=seat.seat_number if seat else None,
                seatClass=seat.seat_class if seat else None,
                passengerId=ticket.passenger_id,
                passportNumber=passenger.passport_number if passenger else None,
                fullName=passenger.full_name if passenger else None,
            )
        )

    meta = ResponseMeta(total=total, page=page, pageSize=page_size)
    return ResponseEnvelope(success=True, message="Dashboard tickets", data=items, meta=meta)


@router.get(
    "/dashboard/matrix-routes",
    response_model=ResponseEnvelope[List[MatrixRouteItem]],
)
def get_dashboard_matrix_routes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, alias="pageSize", ge=1, le=500),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[List[MatrixRouteItem]]:
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        rows, total = service.get_matrix_routes_page(page=page, page_size=page_size)
        items = [MatrixRouteItem(**row) for row in rows]
        meta = ResponseMeta(total=total, page=page, pageSize=page_size)
        return ResponseEnvelope(success=True, message="Dashboard matrix routes", data=items, meta=meta)

    total = session.scalar(select(func.count(RouteEdge.id))) or 0
    offset = (page - 1) * page_size
    edges = list(
        session.scalars(
            select(RouteEdge)
            .order_by(RouteEdge.origin_airport_code.asc(), RouteEdge.destination_airport_code.asc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )

    items = [
        MatrixRouteItem(
            originAirportCode=edge.origin_airport_code,
            destinationAirportCode=edge.destination_airport_code,
            economyBaseCost=edge.economy_base_cost,
            firstClassBaseCost=edge.first_class_base_cost,
            durationMinutes=edge.duration_minutes,
        )
        for edge in edges
    ]

    meta = ResponseMeta(total=total, page=page, pageSize=page_size)
    return ResponseEnvelope(success=True, message="Dashboard matrix routes", data=items, meta=meta)


@router.get(
    "/dashboard/inputs-overview",
    response_model=ResponseEnvelope[InputsOverviewInfo],
)
def get_dashboard_inputs_overview(
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[InputsOverviewInfo]:
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        info = InputsOverviewInfo(**service.get_inputs_overview())
        return ResponseEnvelope(success=True, message="Dashboard inputs overview", data=info)

    info = InputsOverviewInfo(
        totalFlights=session.scalar(select(func.count(Flight.id))) or 0,
        totalSeats=session.scalar(select(func.count(Seat.id))) or 0,
        totalPassengers=session.scalar(select(func.count(Passenger.id))) or 0,
        totalReservations=session.scalar(select(func.count(Reservation.id))) or 0,
        totalTickets=session.scalar(select(func.count(Ticket.id))) or 0,
        totalRouteEdges=session.scalar(select(func.count(RouteEdge.id))) or 0,
        totalEconomyMatrixPairs=session.scalar(select(func.count(RouteEdge.id))) or 0,
        totalFirstClassMatrixPairs=session.scalar(select(func.count(RouteEdge.id))) or 0,
        totalTimeMatrixPairs=session.scalar(select(func.count(RouteEdge.id))) or 0,
    )
    return ResponseEnvelope(success=True, message="Dashboard inputs overview", data=info)


@router.get(
    "/dashboard/flights",
    response_model=ResponseEnvelope[List[FlightDashboardInfo]],
)
def get_dashboard_flights(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, alias="pageSize", ge=1, le=200),
    limit: int | None = Query(default=None, ge=1, le=200),
    only_with_seats: bool = Query(default=True, alias="onlyWithSeats"),
    search: str | None = Query(default=None),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[List[FlightDashboardInfo]]:
    """Lista de vuelos con contadores de asientos."""

    cfg = get_config()
    effective_page_size = limit if limit is not None else page_size
    offset = (page - 1) * effective_page_size

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        flights, total = service.get_flights_page(
            page=page,
            page_size=effective_page_size,
            only_with_seats=only_with_seats,
            search=search,
        )

        items = [FlightDashboardInfo(**f) for f in flights]
        meta = ResponseMeta(total=total, page=page, pageSize=effective_page_size)
        return ResponseEnvelope(success=True, message="Dashboard flights", data=items, meta=meta)

    from ..backend_data.models import Flight as _Flight

    stmt = select(_Flight).order_by(_Flight.scheduled_departure_utc_ms.asc())
    total_stmt = select(func.count(_Flight.id))
    if only_with_seats:
        stmt = stmt.where(_Flight.economy_seats_total.isnot(None))
        total_stmt = total_stmt.where(_Flight.economy_seats_total.isnot(None))

    search_term = (search or "").strip()
    if search_term:
        pattern = f"%{search_term}%"
        search_filter = or_(
            _Flight.flight_code.ilike(pattern),
            _Flight.origin_airport_code.ilike(pattern),
            _Flight.destination_airport_code.ilike(pattern),
        )
        stmt = stmt.where(search_filter)
        total_stmt = total_stmt.where(search_filter)

    total = session.scalar(total_stmt) or 0
    stmt = stmt.offset(offset).limit(effective_page_size)

    flights = list(session.scalars(stmt).all())
    items = [
        FlightDashboardInfo(
            id=f.id,
            flightCode=f.flight_code,
            originAirportCode=f.origin_airport_code,
            destinationAirportCode=f.destination_airport_code,
            scheduledDepartureUtcMs=f.scheduled_departure_utc_ms,
            status=f.status,
            aircraftFleetId=f.aircraft_fleet_id,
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
    meta = ResponseMeta(total=total, page=page, pageSize=effective_page_size)
    return ResponseEnvelope(success=True, message="Dashboard flights", data=items, meta=meta)
#heriberto vargas


@router.get(
    "/dashboard/entry-city",
    response_model=ResponseEnvelope[List[EntryCityAnalyticsItem]],
)
def get_dashboard_entry_city_analytics(
    limit: int = Query(default=10, ge=1, le=50),
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[List[EntryCityAnalyticsItem]]:
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        rows = service.get_entry_city_analytics(limit=limit)
        items = [EntryCityAnalyticsItem(**row) for row in rows]
        return ResponseEnvelope(success=True, message="Dashboard entry-city analytics", data=items)

    from ..backend_data.models import DistributedEvent as _DistributedEvent

    entry_city_expr = func.coalesce(
        func.jsonb_extract_path_text(_DistributedEvent.payload_json, "entryCity"),
        func.jsonb_extract_path_text(_DistributedEvent.payload_json, "entry_city"),
    )

    rows = session.execute(
        select(
            entry_city_expr.label("entry_city"),
            func.count(_DistributedEvent.id).label("total_ops"),
        )
        .where(_DistributedEvent.payload_json.isnot(None))
        .group_by(entry_city_expr)
        .order_by(func.count(_DistributedEvent.id).desc())
    ).all()

    filtered = [
        EntryCityAnalyticsItem(entryCity=str(entry_city), totalOperations=int(total_ops))
        for entry_city, total_ops in rows
        if entry_city and str(entry_city).strip() and str(entry_city).upper() != "UNKNOWN"
    ][:limit]

    return ResponseEnvelope(success=True, message="Dashboard entry-city analytics", data=filtered)


@router.get(
    "/dashboard/sync-metrics",
    response_model=ResponseEnvelope[SyncMetricsInfo],
)
def get_dashboard_sync_metrics(
    session: Session | None = Depends(get_optional_db_session),
) -> ResponseEnvelope[SyncMetricsInfo]:
    cfg = get_config()

    if cfg.node_id == "NODE_3":
        service = MongoDashboardService()
        data = service.get_sync_metrics()
        info = SyncMetricsInfo(**data)
        return ResponseEnvelope(success=True, message="Dashboard sync metrics", data=info)

    from ..backend_data.models import DistributedEvent as _DistributedEvent
    from ..backend_data.models import SyncReplicaLog as _SyncReplicaLog

    total_events = session.scalar(select(func.count(_DistributedEvent.id))) or 0
    conflict_events = session.scalar(
        select(func.count(_DistributedEvent.id)).where(_DistributedEvent.conflict_flag.is_(True))
    ) or 0
    pending_replica_logs = session.scalar(
        select(func.count(_SyncReplicaLog.id)).where(
            _SyncReplicaLog.replication_status.in_(["PENDING", "RETRYING"])
        )
    ) or 0
    failed_replica_logs = session.scalar(
        select(func.count(_SyncReplicaLog.id)).where(_SyncReplicaLog.replication_status == "FAILED")
    ) or 0

    info = SyncMetricsInfo(
        totalEvents=total_events,
        conflictEvents=conflict_events,
        pendingReplicaLogs=pending_replica_logs,
        failedReplicaLogs=failed_replica_logs,
    )
    return ResponseEnvelope(success=True, message="Dashboard sync metrics", data=info)


@router.get(
    "/dashboard/node-health",
    response_model=ResponseEnvelope[List[NodeDatabaseStatusInfo]],
)
def get_dashboard_node_health() -> ResponseEnvelope[List[NodeDatabaseStatusInfo]]:
    cfg = get_config()
    statuses: list[NodeDatabaseStatusInfo] = []

    postgres_nodes = [
        ("NODE_1", cfg.postgres_url_node_1),
        ("NODE_2", cfg.postgres_url_node_2),
    ]
    for node_id, postgres_url in postgres_nodes:
        if not postgres_url:
            statuses.append(
                NodeDatabaseStatusInfo(
                    nodeId=node_id,
                    dbEngine="postgresql",
                    healthy=False,
                    detail="URL no configurada",
                )
            )
            continue
        try:
            engine = create_engine(postgres_url, pool_pre_ping=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            statuses.append(
                NodeDatabaseStatusInfo(
                    nodeId=node_id,
                    dbEngine="postgresql",
                    healthy=True,
                    detail="OK",
                )
            )
        except Exception as exc:
            statuses.append(
                NodeDatabaseStatusInfo(
                    nodeId=node_id,
                    dbEngine="postgresql",
                    healthy=False,
                    detail=str(exc),
                )
            )

    try:
        from ..backend_data.database import mongo_client

        mongo_client().admin.command("ping")
        statuses.append(
            NodeDatabaseStatusInfo(
                nodeId="NODE_3",
                dbEngine="mongodb",
                healthy=True,
                detail="OK",
            )
        )
    except Exception as exc:
        statuses.append(
            NodeDatabaseStatusInfo(
                nodeId="NODE_3",
                dbEngine="mongodb",
                healthy=False,
                detail=str(exc),
            )
        )

    return ResponseEnvelope(success=True, message="Dashboard node health", data=statuses)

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
#heriberto vargas
