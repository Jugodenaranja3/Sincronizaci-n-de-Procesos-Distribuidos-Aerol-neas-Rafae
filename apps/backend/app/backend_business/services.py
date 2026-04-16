from __future__ import annotations

from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from ..backend_data.models import Flight, RouteEdge, Seat
from ..backend_data.repositories.base import BaseRepository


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
        limit: int = 100,
        day_start_ms: Optional[int] = None,
        day_end_ms: Optional[int] = None,
    ) -> List[Flight]:
        stmt: Select[tuple[Flight]] = select(Flight)
        if origin:
            stmt = stmt.where(Flight.origin_airport_code == origin.strip().upper())
        if destination:
            stmt = stmt.where(Flight.destination_airport_code == destination.strip().upper())
        if day_start_ms is not None:
            stmt = stmt.where(Flight.scheduled_departure_utc_ms >= int(day_start_ms))
        if day_end_ms is not None:
            stmt = stmt.where(Flight.scheduled_departure_utc_ms < int(day_end_ms))
        stmt = stmt.order_by(Flight.scheduled_departure_utc_ms).limit(limit)
        return list(self.session.scalars(stmt).all())

    def get_flight(self, flight_id: UUID) -> Optional[Flight]:
        return self.get(Flight, flight_id)

    def list_seats_for_flight(self, flight_id: UUID) -> List[Seat]:
        stmt: Select[tuple[Seat]] = select(Seat).where(Seat.flight_id == flight_id).order_by(Seat.seat_number)
        return list(self.session.scalars(stmt).all())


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

        graph, by_pair = self._load_graph()

        path_cost = self._dijkstra(graph, origin, destination, weight="cost")
        path_time = self._dijkstra(graph, origin, destination, weight="time")

        if path_cost is None and path_time is None:
            return None

        return path_cost or [], path_time or [], by_pair
