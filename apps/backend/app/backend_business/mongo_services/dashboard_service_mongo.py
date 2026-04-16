from __future__ import annotations

import re

from ...backend_data.database import get_mongo_db
from ...backend_data.mongo_seed import (
    COLL_COST_MATRIX_ECONOMY,
    COLL_COST_MATRIX_FIRST_CLASS,
    COLL_DISTRIBUTED_EVENTS,
    COLL_FLIGHTS,
    COLL_PASSENGERS,
    COLL_RESERVATIONS,
    COLL_SEATS,
    COLL_SYNC_REPLICA_LOGS,
    COLL_TIME_MATRIX,
    COLL_TICKETS,
)


class MongoDashboardService:
    def __init__(self) -> None:
        self.db = get_mongo_db()

    def get_summary(self) -> dict:
        total_flights = self.db[COLL_FLIGHTS].count_documents({})
        total_seats = self.db[COLL_SEATS].count_documents({})

        seats_available = self.db[COLL_SEATS].count_documents({"seatState": "AVAILABLE"})
        seats_reserved = self.db[COLL_SEATS].count_documents({"seatState": "RESERVED"})
        seats_sold = self.db[COLL_SEATS].count_documents({"seatState": "SOLD"})
        seats_refund_pending = self.db[COLL_SEATS].count_documents({"seatState": "REFUND_PENDING"})
        seats_refunded_available = self.db[COLL_SEATS].count_documents({"seatState": "REFUNDED_AVAILABLE"})

        total_tickets = self.db[COLL_TICKETS].count_documents({})
        tickets_paid = self.db[COLL_TICKETS].count_documents({"ticketStatus": "PAID"})
        tickets_refund_pending = self.db[COLL_TICKETS].count_documents({"ticketStatus": "REFUND_PENDING"})
        tickets_refunded = self.db[COLL_TICKETS].count_documents({"ticketStatus": "REFUNDED"})

        flights_with_seats = len(self.db[COLL_SEATS].distinct("flightId"))

        return {
            "totalFlights": total_flights,
            "flightsWithSeats": flights_with_seats,
            "flightsWithoutSeats": total_flights - flights_with_seats,
            "totalSeats": total_seats,
            "seatsAvailable": seats_available,
            "seatsReserved": seats_reserved,
            "seatsSold": seats_sold,
            "seatsRefundPending": seats_refund_pending,
            "seatsRefundedAvailable": seats_refunded_available,
            "totalTickets": total_tickets,
            "ticketsPaid": tickets_paid,
            "ticketsRefundPending": tickets_refund_pending,
            "ticketsRefunded": tickets_refunded,
        }

    def get_flights_page(
        self,
        *,
        page: int,
        page_size: int,
        only_with_seats: bool,
        search: str | None = None,
    ) -> tuple[list[dict], int]:
        query: dict = {}
        if only_with_seats:
            flight_ids_with_seats = self.db[COLL_SEATS].distinct("flightId")
            if not flight_ids_with_seats:
                return [], 0
            query = {"_id": {"$in": flight_ids_with_seats}}

        search_term = (search or "").strip()
        if search_term:
            regex = {"$regex": re.escape(search_term), "$options": "i"}
            search_query = {
                "$or": [
                    {"flightCode": regex},
                    {"originAirportCode": regex},
                    {"destinationAirportCode": regex},
                ]
            }
            if query:
                query = {"$and": [query, search_query]}
            else:
                query = search_query

        total = self.db[COLL_FLIGHTS].count_documents(query)
        offset = max(0, (page - 1) * page_size)

        flights = list(
            self.db[COLL_FLIGHTS]
            .find(query)
            .sort("scheduledDepartureDateTimeUtcMs", 1)
            .skip(offset)
            .limit(page_size)
        )

        out = []
        for f in flights:
            fid = f["_id"]
            seats = list(self.db[COLL_SEATS].find({"flightId": fid}))

            eco = [s for s in seats if s.get("seatClass") == "ECONOMY"]
            fst = [s for s in seats if s.get("seatClass") == "FIRST"]

            out.append({
                "id": f["_id"],
                "flightCode": f.get("flightCode", ""),
                "originAirportCode": f.get("originAirportCode", ""),
                "destinationAirportCode": f.get("destinationAirportCode", ""),
                "scheduledDepartureUtcMs": f.get("scheduledDepartureDateTimeUtcMs", 0),
                "status": f.get("status", ""),
                "aircraftFleetId": f.get("aircraftFleetId"),
                "economySeatsTotal": len(eco),
                "firstClassSeatsTotal": len(fst),
                "economySeatsAvailable": sum(1 for s in eco if s.get("seatState") == "AVAILABLE"),
                "firstClassSeatsAvailable": sum(1 for s in fst if s.get("seatState") == "AVAILABLE"),
                "economySeatsSold": sum(1 for s in eco if s.get("seatState") == "SOLD"),
                "firstClassSeatsSold": sum(1 for s in fst if s.get("seatState") == "SOLD"),
                "economySeatsReserved": sum(1 for s in eco if s.get("seatState") == "RESERVED"),
                "firstClassSeatsReserved": sum(1 for s in fst if s.get("seatState") == "RESERVED"),
            })
        return out, total

    def get_entry_city_analytics(self, limit: int = 10) -> list[dict]:
        pipeline = [
            {
                "$project": {
                    "entryCity": {
                        "$ifNull": ["$payloadJson.entryCity", "$payloadJson.entry_city"],
                    }
                }
            },
            {"$match": {"entryCity": {"$nin": [None, "", "UNKNOWN"]}}},
            {"$group": {"_id": "$entryCity", "totalOperations": {"$sum": 1}}},
            {"$sort": {"totalOperations": -1}},
            {"$limit": limit},
        ]

        rows = list(self.db[COLL_DISTRIBUTED_EVENTS].aggregate(pipeline))
        return [{"entryCity": r["_id"], "totalOperations": int(r["totalOperations"])} for r in rows]

    def get_sync_metrics(self) -> dict:
        total_events = self.db[COLL_DISTRIBUTED_EVENTS].count_documents({})
        conflict_events = self.db[COLL_DISTRIBUTED_EVENTS].count_documents({"conflictFlag": True})
        pending_replica_logs = self.db[COLL_SYNC_REPLICA_LOGS].count_documents(
            {"replicationStatus": {"$in": ["PENDING", "RETRYING"]}}
        )
        failed_replica_logs = self.db[COLL_SYNC_REPLICA_LOGS].count_documents(
            {"replicationStatus": "FAILED"}
        )

        return {
            "totalEvents": total_events,
            "conflictEvents": conflict_events,
            "pendingReplicaLogs": pending_replica_logs,
            "failedReplicaLogs": failed_replica_logs,
        }

    def get_status_breakdown(self) -> list[dict]:
        pipeline = [
            {"$group": {"_id": "$status", "total": {"$sum": 1}}},
            {"$sort": {"total": -1}},
        ]
        rows = list(self.db[COLL_FLIGHTS].aggregate(pipeline))
        return [
            {
                "status": str(r.get("_id") or "UNKNOWN"),
                "total": int(r.get("total") or 0),
            }
            for r in rows
        ]

    def get_tickets_page(self, *, page: int, page_size: int, status: str | None = None) -> tuple[list[dict], int]:
        query: dict = {}
        if status:
            query["ticketStatus"] = status

        total = self.db[COLL_TICKETS].count_documents(query)
        offset = max(0, (page - 1) * page_size)

        tickets = list(
            self.db[COLL_TICKETS]
            .find(query)
            .sort("issuedAtUtcMs", -1)
            .skip(offset)
            .limit(page_size)
        )

        passenger_ids = [t.get("passengerId") for t in tickets if t.get("passengerId")]
        flight_ids = [t.get("flightId") for t in tickets if t.get("flightId")]
        seat_ids = [t.get("seatId") for t in tickets if t.get("seatId")]

        passengers = list(self.db[COLL_PASSENGERS].find({"_id": {"$in": passenger_ids}})) if passenger_ids else []
        flights = list(self.db[COLL_FLIGHTS].find({"_id": {"$in": flight_ids}})) if flight_ids else []
        seats = list(self.db[COLL_SEATS].find({"_id": {"$in": seat_ids}})) if seat_ids else []

        pmap = {p.get("_id"): p for p in passengers}
        fmap = {f.get("_id"): f for f in flights}
        smap = {s.get("_id"): s for s in seats}

        out: list[dict] = []
        for ticket in tickets:
            passenger = pmap.get(ticket.get("passengerId")) or {}
            flight = fmap.get(ticket.get("flightId")) or {}
            seat = smap.get(ticket.get("seatId")) or {}
            out.append(
                {
                    "ticketId": ticket.get("_id"),
                    "ticketNumber": ticket.get("ticketNumber", ""),
                    "ticketStatus": ticket.get("ticketStatus", ""),
                    "issuedAtUtcMs": ticket.get("issuedAtUtcMs"),
                    "pricePaid": int(ticket.get("pricePaid", 0) or 0),
                    "flightId": ticket.get("flightId"),
                    "flightCode": flight.get("flightCode"),
                    "seatNumber": seat.get("seatNumber"),
                    "seatClass": seat.get("seatClass"),
                    "passengerId": ticket.get("passengerId"),
                    "passportNumber": passenger.get("passportNumber"),
                    "fullName": passenger.get("fullName"),
                }
            )

        return out, total

    def get_matrix_routes_page(self, *, page: int, page_size: int) -> tuple[list[dict], int]:
        economy_rows = list(self.db[COLL_COST_MATRIX_ECONOMY].find({}))
        first_rows = list(self.db[COLL_COST_MATRIX_FIRST_CLASS].find({}))
        time_rows = list(self.db[COLL_TIME_MATRIX].find({}))

        econ_map = {
            (str(row.get("originAirportCode", "")).strip().upper(), str(row.get("destinationAirportCode", "")).strip().upper()): int(row.get("value", 0) or 0)
            for row in economy_rows
        }
        first_map = {
            (str(row.get("originAirportCode", "")).strip().upper(), str(row.get("destinationAirportCode", "")).strip().upper()): int(row.get("value", 0) or 0)
            for row in first_rows
        }
        time_map = {
            (str(row.get("originAirportCode", "")).strip().upper(), str(row.get("destinationAirportCode", "")).strip().upper()): int(row.get("value", 0) or 0)
            for row in time_rows
        }

        pairs = sorted(set(econ_map.keys()) & set(first_map.keys()))
        total = len(pairs)
        offset = max(0, (page - 1) * page_size)
        selected = pairs[offset : offset + page_size]

        rows: list[dict] = []
        for origin, destination in selected:
            rows.append(
                {
                    "originAirportCode": origin,
                    "destinationAirportCode": destination,
                    "economyBaseCost": int(econ_map[(origin, destination)]),
                    "firstClassBaseCost": int(first_map[(origin, destination)]),
                    "durationMinutes": int(time_map.get((origin, destination), 0) or 0),
                }
            )
        return rows, total

    def get_inputs_overview(self) -> dict:
        economy_rows = list(self.db[COLL_COST_MATRIX_ECONOMY].find({}))
        first_rows = list(self.db[COLL_COST_MATRIX_FIRST_CLASS].find({}))

        econ_pairs = {
            (str(row.get("originAirportCode", "")).strip().upper(), str(row.get("destinationAirportCode", "")).strip().upper())
            for row in economy_rows
        }
        first_pairs = {
            (str(row.get("originAirportCode", "")).strip().upper(), str(row.get("destinationAirportCode", "")).strip().upper())
            for row in first_rows
        }
        route_pairs = econ_pairs & first_pairs

        return {
            "totalFlights": self.db[COLL_FLIGHTS].count_documents({}),
            "totalSeats": self.db[COLL_SEATS].count_documents({}),
            "totalPassengers": self.db[COLL_PASSENGERS].count_documents({}),
            "totalReservations": self.db[COLL_RESERVATIONS].count_documents({}),
            "totalTickets": self.db[COLL_TICKETS].count_documents({}),
            "totalRouteEdges": len(route_pairs),
            "totalEconomyMatrixPairs": self.db[COLL_COST_MATRIX_ECONOMY].count_documents({}),
            "totalFirstClassMatrixPairs": self.db[COLL_COST_MATRIX_FIRST_CLASS].count_documents({}),
            "totalTimeMatrixPairs": self.db[COLL_TIME_MATRIX].count_documents({}),
        }
#heriberto vargas