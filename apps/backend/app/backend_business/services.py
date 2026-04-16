from __future__ import annotations

from typing import Dict, List, Optional, Tuple
from uuid import UUID, uuid4
from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from ..backend_data.models import Aircraft, AircraftModel, Airport, Flight, RouteEdge, Seat
from ..backend_data.repositories.base import BaseRepository
from ..backend_data.seat_seeding import seed_all_available_seats_for_flight


class FlightService(BaseRepository):
    """Servicios de lectura de vuelos para Persona 2.

    Usa los modelos de backend_data y devuelve entidades ORM;
    el router se encarga de mapearlas a schemas Pydantic.
    """

    def search_flights(
        self,
        *,
        origin: Optional[str] = None,
        destination: Optional[str] = None,
        departure_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Flight]:
        stmt: Select[tuple[Flight]] = select(Flight)
        if origin:
            stmt = stmt.where(Flight.origin_airport_code == origin.strip().upper())
        if destination:
            stmt = stmt.where(Flight.destination_airport_code == destination.strip().upper())
        if departure_date:
            start_ms, end_ms = self._departure_date_range(departure_date)
            stmt = stmt.where(
                Flight.scheduled_departure_utc_ms >= start_ms,
                Flight.scheduled_departure_utc_ms < end_ms,
            )
        stmt = stmt.order_by(Flight.scheduled_departure_utc_ms).limit(limit)
        flights = list(self.session.scalars(stmt).all())
        if flights or not origin or not destination:
            return flights
        return self.generate_flights_for_route(origin, destination, departure_date)

    def get_flight(self, flight_id: UUID) -> Optional[Flight]:
        return self.get(Flight, flight_id)

    def list_seats_for_flight(self, flight_id: UUID) -> List[Seat]:
        stmt: Select[tuple[Seat]] = select(Seat).where(Seat.flight_id == flight_id).order_by(Seat.seat_number)
        return list(self.session.scalars(stmt).all())

    def _departure_date_range(self, departure_date: str) -> tuple[int, int]:
        parsed = datetime.strptime(departure_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        start_ms = int(parsed.timestamp() * 1000)
        end_ms = int((parsed + timedelta(days=1)).timestamp() * 1000)
        return start_ms, end_ms

    def _ensure_default_aircraft(self) -> Aircraft:
        aircraft = self.session.scalars(select(Aircraft)).first()
        if aircraft:
            return aircraft

        aircraft_model = self.session.scalars(select(AircraftModel)).first()
        if not aircraft_model:
            aircraft_model = AircraftModel(
                id=uuid4(),
                code="B777",
                manufacturer="Boeing",
                model_name="Boeing 777",
                economy_seat_count=240,
                first_class_seat_count=60,
            )
            self.session.add(aircraft_model)
            self.session.flush()

        aircraft = Aircraft(
            id=uuid4(),
            registration="N/A",
            fleet_id="DEMO",
            aircraft_model_id=aircraft_model.id,
        )
        self.session.add(aircraft)
        self.session.flush()
        return aircraft

    def _get_direct_route_cost(self, origin: str, destination: str) -> Optional[tuple[int, int]]:
        stmt: Select[tuple[RouteEdge]] = select(RouteEdge).where(
            RouteEdge.origin_airport_code == origin.strip().upper(),
            RouteEdge.destination_airport_code == destination.strip().upper(),
        )
        edge = self.session.scalars(stmt).first()
        if edge is None:
            return None
        return edge.economy_base_cost, edge.first_class_base_cost

    def _get_route_cost_from_path(self, path: List[str]) -> Optional[tuple[int, int]]:
        if len(path) < 2:
            return None

        total_economy = 0
        total_first_class = 0
        for i in range(len(path) - 1):
            stmt: Select[tuple[RouteEdge]] = select(RouteEdge).where(
                RouteEdge.origin_airport_code == path[i],
                RouteEdge.destination_airport_code == path[i + 1],
            )
            edge = self.session.scalars(stmt).first()
            if edge is None:
                return None
            total_economy += edge.economy_base_cost
            total_first_class += edge.first_class_base_cost

        return total_economy, total_first_class

    def _find_one_stop_connection(self, origin: str, destination: str) -> Optional[tuple[str, int, int]]:
        origin = origin.strip().upper()
        destination = destination.strip().upper()
        best_intermediate: Optional[tuple[str, int, int]] = None

        origin_edges: List[RouteEdge] = list(
            self.session.scalars(
                select(RouteEdge).where(RouteEdge.origin_airport_code == origin)
            ).all()
        )

        for first_leg in origin_edges:
            intermediate = first_leg.destination_airport_code
            if intermediate == destination or intermediate == origin:
                continue

            second_leg: Optional[RouteEdge] = self.session.scalars(
                select(RouteEdge).where(
                    RouteEdge.origin_airport_code == intermediate,
                    RouteEdge.destination_airport_code == destination,
                )
            ).first()
            if second_leg is None:
                continue

            total_economy = first_leg.economy_base_cost + second_leg.economy_base_cost
            total_first_class = first_leg.first_class_base_cost + second_leg.first_class_base_cost
            if best_intermediate is None or total_economy < best_intermediate[1]:
                best_intermediate = (intermediate, total_economy, total_first_class)

        return best_intermediate

    def _flight_exists(self, origin: str, destination: str, departure_date: Optional[str], via: Optional[str] = None) -> bool:
        stmt: Select[tuple[Flight]] = select(Flight).where(
            Flight.origin_airport_code == origin.strip().upper(),
            Flight.destination_airport_code == destination.strip().upper(),
        )
        if departure_date:
            start_ms, end_ms = self._departure_date_range(departure_date)
            stmt = stmt.where(
                Flight.scheduled_departure_utc_ms >= start_ms,
                Flight.scheduled_departure_utc_ms < end_ms,
            )
        if via:
            stmt = stmt.where(Flight.flight_code.ilike(f"%via {via}%"))
        return self.session.scalars(stmt).first() is not None

    def generate_flights_for_route(
        self,
        origin: str,
        destination: str,
        departure_date: Optional[str] = None,
    ) -> List[Flight]:
        origin = origin.strip().upper()
        destination = destination.strip().upper()
        departure_date = departure_date or datetime.utcnow().strftime("%Y-%m-%d")
        start_ms, _ = self._departure_date_range(departure_date)
        departure_time = start_ms + 12 * 60 * 60 * 1000

        aircraft = self._ensure_default_aircraft()
        generated: List[Flight] = []

        # Ensure airports exist
        self._ensure_airport_exists(origin)
        self._ensure_airport_exists(destination)

        # Check if flight already exists for this date
        if self._flight_exists(origin, destination, departure_date):
            return generated  # Return empty list, flight already exists

        flight_code = f"AR-{origin}-{destination}-{departure_date.replace('-', '')}"
        direct_cost = self._get_direct_route_cost(origin, destination)
        is_direct = direct_cost is not None
        stopover_airports = None

        if direct_cost:
            economy_price, first_class_price = direct_cost
        else:
            route_result = RouteService(self.session).compute_optimal_routes(origin, destination)
            route_cost = None
            route_path: Optional[List[str]] = None
            if route_result is not None:
                path_cost, _path_time, _ = route_result
                if path_cost and len(path_cost) > 2:
                    route_path = path_cost
                    route_cost = self._get_route_cost_from_path(route_path)

            if route_cost:
                economy_price, first_class_price = route_cost
                via_segment = "-via-".join(route_path[1:-1]) if route_path and len(route_path) > 2 else "via"
                flight_code = f"AR-{origin}-{via_segment}-{destination}-{departure_date.replace('-', '')}"
                stopover_airports = ",".join(route_path[1:-1]) if route_path and len(route_path) > 2 else None
                is_direct = False  # Override: this is not direct
            else:
                # Default prices for routes not in matrices or disconnected paths
                economy_price = 200
                first_class_price = 500

        flight = Flight(
            id=uuid4(),
            flight_code=flight_code,
            origin_airport_code=origin,
            destination_airport_code=destination,
            scheduled_departure_utc_ms=departure_time,
            status="SCHEDULED",
            aircraft_id=aircraft.id,
            aircraft_registration=aircraft.registration,
            aircraft_fleet_id=aircraft.fleet_id,
            economy_seats_total=240,
            first_class_seats_total=60,
            economy_seats_available=240,
            first_class_seats_available=60,
            economy_seats_sold=0,
            first_class_seats_sold=0,
            economy_seats_reserved=0,
            first_class_seats_reserved=0,
            economy_price=economy_price,
            first_class_price=first_class_price,
            is_direct=is_direct,
            stopover_airports=stopover_airports,
        )
        self.session.add(flight)
        self.session.flush()
        seed_all_available_seats_for_flight(self.session, flight)
        generated.append(flight)

        if generated:
            self.session.commit()
        return generated

    def _ensure_airport_exists(self, code: str) -> None:
        """Ensure an airport exists in the database, creating it if necessary."""
        code = code.strip().upper()
        if not code:
            return
        exists = self.session.scalars(select(Airport).where(Airport.code == code)).first()
        if exists:
            return
        # Create airport with default values
        airport = Airport(
            id=uuid4(),
            code=code,
            city_name=code,  # Use code as city name for now
            country_code="ZZ",  # Default country code
            utc_offset_minutes=0,
            is_active=True,
        )
        self.session.add(airport)


class RouteService(BaseRepository):
    """Servicios de cálculo de rutas óptimas (Dijkstra sobre RouteEdge).

    Para Persona 2 es suficiente calcular rutas punto a punto usando
    economía como costo y duración en minutos como tiempo.
    """

    def _load_graph(self) -> Tuple[
        Dict[str, List[Tuple[str, RouteEdge]]],
        Dict[Tuple[str, str], RouteEdge],
    ]:
        edges: List[RouteEdge] = list(self.session.scalars(select(RouteEdge)).all())
        graph: Dict[str, List[Tuple[str, RouteEdge]]] = {}
        by_pair: Dict[Tuple[str, str], RouteEdge] = {}
        for e in edges:
            graph.setdefault(e.origin_airport_code, []).append((e.destination_airport_code, e))
            by_pair[(e.origin_airport_code, e.destination_airport_code)] = e
        return graph, by_pair

    def _dijkstra(
        self,
        graph: Dict[str, List[Tuple[str, RouteEdge]]],
        origin: str,
        destination: str,
        *,
        weight: str,
    ) -> Optional[List[str]]:
        import heapq

        if origin not in graph:
            return None

        dist: Dict[str, int] = {origin: 0}
        prev: Dict[str, Optional[str]] = {origin: None}
        heap: List[Tuple[int, str]] = [(0, origin)]

        while heap:
            current_dist, node = heapq.heappop(heap)
            if node == destination:
                break
            if current_dist > dist.get(node, float("inf")):
                continue
            for neighbor, edge in graph.get(node, []):
                if weight == "cost":
                    w = edge.economy_base_cost
                else:
                    w = edge.duration_minutes or 0
                nd = current_dist + int(w)
                if nd < dist.get(neighbor, float("inf")):
                    dist[neighbor] = nd
                    prev[neighbor] = node
                    heapq.heappush(heap, (nd, neighbor))

        if destination not in dist:
            return None

        # Reconstruir camino
        path: List[str] = []
        cur: Optional[str] = destination
        while cur is not None:
            path.append(cur)
            cur = prev.get(cur)
        path.reverse()
        return path

    def compute_optimal_routes(
        self,
        origin: str,
        destination: str,
    ) -> Optional[Tuple[List[str], List[str], Dict[Tuple[str, str], RouteEdge]]]:
        """Devuelve rutas óptimas por costo y por tiempo.

        Retorna (path_cost, path_time, edges_by_pair) o None si no hay ruta.
        Si origin == destination, retorna None (caso trivial: ya estás en el destino).
        """

        origin = origin.strip().upper()
        destination = destination.strip().upper()

        if origin == destination:
            return [origin], [origin], {}

        direct_edge = self.session.scalars(
            select(RouteEdge).where(
                RouteEdge.origin_airport_code == origin,
                RouteEdge.destination_airport_code == destination,
            )
        ).first()
        if direct_edge is not None:
            return [origin, destination], [origin, destination], {(origin, destination): direct_edge}

        graph, by_pair = self._load_graph()

        path_cost = self._dijkstra(graph, origin, destination, weight="cost")
        path_time = self._dijkstra(graph, origin, destination, weight="time")

        if path_cost is None and path_time is None:
            return None

        return path_cost or [], path_time or [], by_pair
