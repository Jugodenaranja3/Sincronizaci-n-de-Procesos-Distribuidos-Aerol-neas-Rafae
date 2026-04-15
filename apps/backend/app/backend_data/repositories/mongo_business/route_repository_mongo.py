from __future__ import annotations

from typing import Any


class MongoRouteRepository:
    def __init__(self, edges: list[dict[str, Any]]) -> None:
        self.edges = edges

    def load_graph(self) -> tuple[dict[str, list[tuple[str, dict[str, Any]]]], dict[tuple[str, str], dict[str, Any]]]:
        graph: dict[str, list[tuple[str, dict[str, Any]]]] = {}
        by_pair: dict[tuple[str, str], dict[str, Any]] = {}

        for e in self.edges:
            origin = e.get("originAirportCode", "")
            destination = e.get("destinationAirportCode", "")
            if not origin or not destination:
                continue

            graph.setdefault(origin, []).append((destination, e))
            by_pair[(origin, destination)] = e

        return graph, by_pair