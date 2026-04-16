
-- Add new columns to flights table
ALTER TABLE flights ADD COLUMN is_direct BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE flights ADD COLUMN stopover_airports VARCHAR(256);

-- Update existing flights based on flight_code
UPDATE flights SET is_direct = FALSE WHERE flight_code LIKE '%-via-%';

-- Extract stopover airports from flight codes like 'AR-ATL-via-LAX-PEK-20280101'
UPDATE flights 
SET stopover_airports = substring(flight_code FROM 'AR-[^-]+-via-([^-]+(?:-[^-]+)*)-[^-]+-[0-9]+')
WHERE flight_code LIKE '%-via-%' AND flight_code ~ 'AR-[^-]+-via-([^-]+(?:-[^-]+)*)-[^-]+-[0-9]+';
