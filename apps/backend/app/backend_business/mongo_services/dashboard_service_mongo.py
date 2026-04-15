from __future__ import annotations

from ...backend_data.database import get_mongo_db
from ...backend_data.mongo_seed import COLL_FLIGHTS, COLL_SEATS, COLL_TICKETS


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

    def get_flights(self, limit: int = 50) -> list[dict]:
        flights = list(
            self.db[COLL_FLIGHTS]
            .find({})
            .sort("scheduledDepartureDateTimeUtcMs", 1)
            .limit(limit)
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
                "economySeatsTotal": len(eco),
                "firstClassSeatsTotal": len(fst),
                "economySeatsAvailable": sum(1 for s in eco if s.get("seatState") == "AVAILABLE"),
                "firstClassSeatsAvailable": sum(1 for s in fst if s.get("seatState") == "AVAILABLE"),
                "economySeatsSold": sum(1 for s in eco if s.get("seatState") == "SOLD"),
                "firstClassSeatsSold": sum(1 for s in fst if s.get("seatState") == "SOLD"),
                "economySeatsReserved": sum(1 for s in eco if s.get("seatState") == "RESERVED"),
                "firstClassSeatsReserved": sum(1 for s in fst if s.get("seatState") == "RESERVED"),
            })
        return out
#heriberto vargas