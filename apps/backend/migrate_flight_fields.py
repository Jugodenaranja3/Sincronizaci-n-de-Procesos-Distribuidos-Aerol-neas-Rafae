import sys
sys.path.append('.')
from app.backend_data.database import get_session_factory
from sqlalchemy import text

session = get_session_factory()()

# Add new columns
try:
    session.execute(text('ALTER TABLE flights ADD COLUMN IF NOT EXISTS is_direct BOOLEAN NOT NULL DEFAULT TRUE'))
    session.execute(text('ALTER TABLE flights ADD COLUMN IF NOT EXISTS stopover_airports VARCHAR(256)'))
    session.commit()
    print('Columns added successfully')
except Exception as e:
    print(f'Error adding columns: {e}')
    session.rollback()

# Update existing flights
try:
    # Mark connecting flights
    session.execute(text("UPDATE flights SET is_direct = FALSE WHERE flight_code LIKE '%-via-%'"))

    # Extract stopover airports - simplified approach
    flights = session.execute(text("SELECT id, flight_code FROM flights WHERE flight_code LIKE '%-via-%'")).fetchall()

    for flight_id, flight_code in flights:
        # Parse flight code like 'AR-ATL-via-LAX-PEK-20280101'
        parts = flight_code.split('-')
        if len(parts) >= 5 and 'via' in parts:
            via_index = parts.index('via')
            stopovers = []
            i = via_index + 1
            while i < len(parts) and not parts[i].isdigit():
                if parts[i] != 'via':
                    stopovers.append(parts[i])
                i += 1
            if stopovers:
                stopover_str = ','.join(stopovers)
                session.execute(text('UPDATE flights SET stopover_airports = :stops WHERE id = :fid'),
                              {'stops': stopover_str, 'fid': flight_id})

    session.commit()
    print('Flights updated successfully')
except Exception as e:
    print(f'Error updating flights: {e}')
    session.rollback()

session.close()