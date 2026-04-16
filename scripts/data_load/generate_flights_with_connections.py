#!/usr/bin/env python3
"""
Script para generar vuelos de prueba con escalas y subirlos a la base de datos.
Carga vuelos directos y vuelos con escalas (multi-segmento) en PostgreSQL y MongoDB.
"""

import sys
from uuid import uuid4
from datetime import datetime, timedelta
import os

# Add backend path
backend_path = os.path.join(os.path.dirname(__file__), '..', '..', 'apps', 'backend')
sys.path.insert(0, backend_path)

from app.backend_data.database import get_session_factory
from app.backend_data.models import Flight, Aircraft, AircraftModel
from app.settings import get_config
from app.backend_data.time_utils import utc_now_ms

# Price matrix from CSV
FIRST_CLASS_PRICES = {
    "ATL": {"TYO": 1890, "LAX": 540, "FRA": 1080, "SIN": 2025, "MAD": 1080, "DFW": 270, "SAO": 1215},
    "PEK": {"DXB": 945, "TYO": 675, "LON": 1215, "PAR": 1283, "SIN": 810, "MAD": 1283, "AMS": 1215, "DFW": 1553, "CAN": 270, "SAO": 2295},
    "DXB": {"PEK": 945, "TYO": 1013, "LON": 878, "LAX": 1755, "PAR": 945, "FRA": 810, "IST": 540, "SIN": 810, "AMS": 878, "DFW": 1620, "CAN": 878, "SAO": 1890},
    "TYO": {"ATL": 1890, "PEK": 675, "DXB": 1013, "LAX": 810, "FRA": 1215, "SIN": 540, "MAD": 1890, "AMS": 1350, "SAO": 2160},
    "LAX": {"ATL": 540, "DXB": 1755, "TYO": 810, "FRA": 1215, "LON": 1080, "IST": 1350, "DFW": 270, "SAO": 1620},
    "FRA": {"ATL": 1080, "PEK": 1215, "DXB": 810, "TYO": 1215, "LAX": 1215, "LON": 270, "PAR": 270, "IST": 810, "SIN": 1620, "AMS": 270, "SAO": 1890},
    "LON": {"PEK": 1215, "DXB": 878, "TYO": 1350, "LAX": 1080, "FRA": 270, "PAR": 270, "MAD": 540, "IST": 810, "AMS": 270, "DFW": 1620, "SAO": 1890},
    "PAR": {"PEK": 1283, "DXB": 945, "FRA": 270, "LON": 270, "MAD": 540, "IST": 810, "AMS": 270, "SAO": 1890},
    "SIN": {"ATL": 2025, "PEK": 810, "DXB": 810, "TYO": 540, "LAX": 1350, "FRA": 1620, "IST": 1080, "AMS": 1620, "SAO": 2295},
    "MAD": {"ATL": 1080, "PEK": 1283, "TYO": 1890, "FRA": 540, "LON": 540, "PAR": 540, "IST": 810, "AMS": 540, "SAO": 1620},
    "IST": {"DXB": 540, "LAX": 1350, "FRA": 810, "LON": 810, "PAR": 810, "SIN": 1080, "MAD": 810, "AMS": 810},
    "AMS": {"PEK": 1215, "DXB": 878, "FRA": 270, "LON": 270, "PAR": 270, "MAD": 540, "IST": 810, "SAO": 1890},
    "DFW": {"ATL": 270, "PEK": 1553, "DXB": 1620, "LAX": 270, "LON": 1620, "SAO": 1350},
    "CAN": {"PEK": 270, "DXB": 878},
    "SAO": {"ATL": 1215, "PEK": 2295, "DXB": 1890, "TYO": 2160, "LAX": 1620, "FRA": 1890, "LON": 1890, "PAR": 1890, "SIN": 2295, "MAD": 1620, "DFW": 1350, "AMS": 1890}
}

ECONOMY_MULTIPLIER = 0.6

# Connecting routes: (origin, intermediate, destination)
CONNECTING_ROUTES = [
    ("ATL", "DXB", "SIN"),  # ATL -> DXB (945) -> SIN (810) = 1755
    ("ATL", "DXB", "TYO"),  # ATL -> DXB (945) -> TYO (1013) = 1958
    ("ATL", "LAX", "SIN"),  # ATL -> LAX (540) -> SIN (1350) = 1890
    ("PEK", "DXB", "SAO"),  # PEK -> DXB (945) -> SAO (1890) = 2835
    ("PEK", "DXB", "LON"),  # PEK -> DXB (945) -> LON (878) = 1823
    ("PEK", "AMS", "SAO"),  # PEK -> AMS (1215) -> SAO (1890) = 3105
    ("LON", "FRA", "SAO"),  # LON -> FRA (270) -> SAO (1890) = 2160
    ("LAX", "DFW", "SAO"),  # LAX -> DFW (270) -> SAO (1350) = 1620
    ("TYO", "DXB", "LON"),  # TYO -> DXB (1013) -> LON (878) = 1891
    ("DXB", "AMS", "SAO"),  # DXB -> AMS (878) -> SAO (1890) = 2768
]

def generate_flights_postgres(session):
    """Generate demo flights in PostgreSQL (NODE_1, NODE_2)"""
    print("🔄 Generating flights for PostgreSQL...")
    
    # Get or create an aircraft for seating
    aircraft = session.query(Aircraft).first()
    if not aircraft:
        print("⚠️ No aircraft found. Creating default aircraft...")
        aircraft_model = session.query(AircraftModel).first()
        if not aircraft_model:
            aircraft_model = AircraftModel(
                id=uuid4(),
                code="B777",
                manufacturer="Boeing",
                model_name="Boeing 777",
                economy_seat_count=240,
                first_class_seat_count=60
            )
            session.add(aircraft_model)
            session.flush()
        
        aircraft = Aircraft(
            id=uuid4(),
            registration="N/A",
            fleet_id="DEMO",
            aircraft_model_id=aircraft_model.id
        )
        session.add(aircraft)
        session.flush()
    
    aircraft_id = aircraft.id
    aircraft_model_id = aircraft.aircraft_model_id
    
    now = utc_now_ms()
    base_departure_time = now + (24 * 3600 * 1000)  # Tomorrow
    
    flights_created = 0
    
    # Create DIRECT flights for all connections in matrix
    for origin in FIRST_CLASS_PRICES:
        for destination in FIRST_CLASS_PRICES[origin]:
            flight_code = f"AR{flights_created:04d}"
            departure_time = base_departure_time + (flights_created * 3600 * 1000)  # Staggered departures
            
            flight = Flight(
                id=uuid4(),
                flight_code=flight_code,
                origin_airport_code=origin,
                destination_airport_code=destination,
                scheduled_departure_utc_ms=departure_time,
                status="SCHEDULED",
                aircraft_id=aircraft_id,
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
            )
            session.add(flight)
            flights_created += 1
    
    # Create CONNECTING flights
    for origin, intermediate, destination in CONNECTING_ROUTES:
        flight_code = f"AR{flights_created:04d}"
        departure_time = base_departure_time + (flights_created * 3600 * 1000)
        
        # Store connection info in flight_code pattern: "ARXXXX (via INTERMEDIATE)"
        flight_code_with_stop = f"{flight_code} (via {intermediate})"
        
        flight = Flight(
            id=uuid4(),
            flight_code=flight_code_with_stop,
            origin_airport_code=origin,
            destination_airport_code=destination,
            scheduled_departure_utc_ms=departure_time,
            status="SCHEDULED",
            aircraft_id=aircraft_id,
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
        )
        session.add(flight)
        flights_created += 1
    
    session.commit()
    print(f"✅ Created {flights_created} flights in PostgreSQL")
    return flights_created

def generate_flights_mongodb():
    """Generate demo flights in MongoDB (NODE_3)"""
    print("🔄 Generating flights for MongoDB...")
    
    try:
        from pymongo import MongoClient
        from app.settings import MONGODB_URI, MONGODB_DB_NAME
        
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        db = client[MONGODB_DB_NAME]
        flights_collection = db['flights']
        
        # Clear existing flights
        flights_collection.delete_many({})
        
        now = utc_now_ms()
        base_departure_time = now + (24 * 3600 * 1000)
        
        flights_created = 0
        
        # Create DIRECT flights
        for origin in FIRST_CLASS_PRICES:
            for destination in FIRST_CLASS_PRICES[origin]:
                flight_code = f"AR{flights_created:04d}"
                departure_time = base_departure_time + (flights_created * 3600 * 1000)
                
                flight_doc = {
                    "flightCode": flight_code,
                    "originAirportCode": origin,
                    "destinationAirportCode": destination,
                    "scheduledDepartureDateTimeUtcMs": departure_time,
                    "status": "SCHEDULED",
                    "aircraftRegistration": "N/A",
                    "aircraftFleetId": "DEMO",
                }
                flights_collection.insert_one(flight_doc)
                flights_created += 1
        
        # Create CONNECTING flights
        for origin, intermediate, destination in CONNECTING_ROUTES:
            flight_code = f"AR{flights_created:04d}"
            departure_time = base_departure_time + (flights_created * 3600 * 1000)
            
            flight_code_with_stop = f"{flight_code} (via {intermediate})"
            
            flight_doc = {
                "flightCode": flight_code_with_stop,
                "originAirportCode": origin,
                "destinationAirportCode": destination,
                "scheduledDepartureDateTimeUtcMs": departure_time,
                "status": "SCHEDULED",
                "aircraftRegistration": "N/A",
                "aircraftFleetId": "DEMO",
            }
            flights_collection.insert_one(flight_doc)
            flights_created += 1
        
        client.close()
        print(f"✅ Created {flights_created} flights in MongoDB")
        return flights_created
        
    except Exception as e:
        print(f"⚠️ MongoDB connection failed: {e}")
        return 0

def main():
    print("=" * 60)
    print("🚀 FLIGHT GENERATION SCRIPT")
    print("=" * 60)
    
    cfg = get_config()
    print(f"📍 Current Node: {cfg.node_id}")
    print(f"🗄️  PostgreSQL URL: {cfg.postgres_url}")
    print()
    
    if cfg.node_id in ["NODE_1", "NODE_2"]:
        # PostgreSQL
        try:
            session_factory = get_session_factory()
            session = session_factory()
            flights_created = generate_flights_postgres(session)
            session.close()
        except Exception as e:
            print(f"❌ Error generating PostgreSQL flights: {e}")
            return 1
    
    elif cfg.node_id == "NODE_3":
        # MongoDB
        try:
            flights_created = generate_flights_mongodb()
        except Exception as e:
            print(f"❌ Error generating MongoDB flights: {e}")
            return 1
    
    print()
    print("=" * 60)
    print("✅ Flight generation complete!")
    print("=" * 60)
    print()
    print("📊 Summary:")
    print(f"   - Direct flights generated: ~{len(FIRST_CLASS_PRICES) * 15}")
    print(f"   - Connecting flights: {len(CONNECTING_ROUTES)}")
    print(f"   - Total routes: {len(FIRST_CLASS_PRICES) * 15 + len(CONNECTING_ROUTES)}")
    print()
    print("🎫 Sample routes:")
    for i, (o, mid, d) in enumerate(CONNECTING_ROUTES[:3]):
        p1 = FIRST_CLASS_PRICES.get(o, {}).get(mid, 0)
        p2 = FIRST_CLASS_PRICES.get(mid, {}).get(d, 0)
        total_fc = p1 + p2
        total_ec = int(total_fc * ECONOMY_MULTIPLIER)
        print(f"   {o} → {mid} → {d}  |  FC: ${total_fc}  |  EC: ${total_ec}")
    print()
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
