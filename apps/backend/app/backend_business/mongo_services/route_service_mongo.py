from __future__ import annotations

import heapq
from typing import Any

from ...backend_data.database import get_mongo_db
from ...backend_data.mongo_seed import (
    COLL_COST_MATRIX_ECONOMY,
    COLL_COST_MATRIX_FIRST_CLASS,
    COLL_TIME_MATRIX,
)
from ...backend_data.repositories.mongo_business.route_repository_mongo import (
    MongoRouteRepository,
)


class MongoRouteService:
    def __init__(self) -> None:
        self.db = get_mongo_db()

    def _load_edges(self) -> list[dict[str, Any]]:
        economy_rows = list(self.db[COLL_COST_MATRIX_ECONOMY].find({}))
        first_rows = list(self.db[COLL_COST_MATRIX_FIRST_CLASS].find({}))
        time_rows = list(self.db[COLL_TIME_MATRIX].find({}))

        econ_map = {
            (r.get("originAirportCode"), r.get("destinationAirportCode")): r.get("value")
            for r in economy_rows
        }
        first_map = {
            (r.get("originAirportCode"), r.get("destinationAirportCode")): r.get("value")
            for r in first_rows
        }
        time_map = {
            (r.get("originAirportCode"), r.get("destinationAirportCode")): r.get("value")
            for r in time_rows
        }

        edges: list[dict[str, Any]] = []
        for pair in set(econ_map) & set(first_map):
            origin, destination = pair
            if not origin or not destination or origin == destination:
                continue
            edges.append(
                {
                    "originAirportCode": origin,
                    "destinationAirportCode": destination,
                    "economyBaseCost": int(econ_map[pair]),
                    "firstClassBaseCost": int(first_map[pair]),
                    "durationMinutes": int(time_map.get(pair, 0) or 0),
                }
            )
        return edges

    def _dijkstra(
        self,
        graph: dict[str, list[tuple[str, dict[str, Any]]]],
        origin: str,
        destination: str,
        *,
        weight: str,
    ) -> list[str] | None:
        if origin not in graph:
            return None

        dist: dict[str, int] = {origin: 0}
        prev: dict[str, str | None] = {origin: None}
        heap: list[tuple[int, str]] = [(0, origin)]

        while heap:
            current_dist, node = heapq.heappop(heap)
            if node == destination:
                break
            if current_dist > dist.get(node, 10**18):
                continue

            for neighbor, edge in graph.get(node, []):
                if weight == "cost":
                    w = int(edge.get("economyBaseCost", 0) or 0)
                else:
                    w = int(edge.get("durationMinutes", 0) or 0)

                nd = current_dist + w
                if nd < dist.get(neighbor, 10**18):
                    dist[neighbor] = nd
                    prev[neighbor] = node
                    heapq.heappush(heap, (nd, neighbor))

        if destination not in dist:
            return None

        path: list[str] = []
        cur: str | None = destination
        while cur is not None:
            path.append(cur)
            cur = prev.get(cur)
        path.reverse()
        return path

    def compute_optimal_routes(
        self,
        origin: str,
        destination: str,
    ) -> tuple[list[str], list[str], dict[tuple[str, str], dict[str, Any]]] | None:
        origin = origin.strip().upper()
        destination = destination.strip().upper()

        if origin == destination:
            return [origin], [origin], {}

        edges = self._load_edges()
        repo = MongoRouteRepository(edges)
        graph, by_pair = repo.load_graph()

        direct_edge = by_pair.get((origin, destination))
        if direct_edge is not None:
            return [origin, destination], [origin, destination], by_pair

        path_cost = self._dijkstra(graph, origin, destination, weight="cost")
        path_time = self._dijkstra(graph, origin, destination, weight="time")

        if path_cost is None and path_time is None:
            return None

        return path_cost or [], path_time or [], by_pair