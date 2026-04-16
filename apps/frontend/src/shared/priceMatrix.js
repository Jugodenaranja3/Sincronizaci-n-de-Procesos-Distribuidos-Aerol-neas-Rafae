/**
 * Price Matrix utilities - Load and manage fare pricing for economy and first class
 */

// First class pricing matrix (origin -> destination -> price)
const FIRST_CLASS_PRICES = {
  ATL: { TYO: 1890, LAX: 540, FRA: 1080, SIN: 2025, MAD: 1080, DFW: 270, SAO: 1215 },
  PEK: { DXB: 945, TYO: 675, LON: 1215, PAR: 1283, SIN: 810, MAD: 1283, AMS: 1215, DFW: 1553, CAN: 270, SAO: 2295 },
  DXB: { PEK: 945, TYO: 1013, LON: 878, LAX: 1755, PAR: 945, FRA: 810, IST: 540, SIN: 810, AMS: 878, DFW: 1620, CAN: 878, SAO: 1890 },
  TYO: { ATL: 1890, PEK: 675, DXB: 1013, LAX: 810, FRA: 1215, SIN: 540, MAD: 1890, AMS: 1350, SAO: 2160 },
  LAX: { ATL: 540, DXB: 1755, TYO: 810, FRA: 1215, LON: 1080, IST: 1350, DFW: 270, SAO: 1620 },
  FRA: { ATL: 1080, PEK: 1215, DXB: 810, TYO: 1215, LAX: 1215, LON: 270, PAR: 270, IST: 810, SIN: 1620, AMS: 270, SAO: 1890 },
  LON: { PEK: 1215, DXB: 878, TYO: 1350, LAX: 1080, FRA: 270, PAR: 270, MAD: 540, IST: 810, AMS: 270, DFW: 1620, SAO: 1890 },
  PAR: { PEK: 1283, DXB: 945, FRA: 270, LON: 270, MAD: 540, IST: 810, AMS: 270, SAO: 1890 },
  SIN: { ATL: 2025, PEK: 810, DXB: 810, TYO: 540, LAX: 1350, FRA: 1620, IST: 1080, AMS: 1620, SAO: 2295 },
  MAD: { ATL: 1080, PEK: 1283, TYO: 1890, FRA: 540, LON: 540, PAR: 540, IST: 810, AMS: 540, SAO: 1620 },
  IST: { DXB: 540, LAX: 1350, FRA: 810, LON: 810, PAR: 810, SIN: 1080, MAD: 810, AMS: 810 },
  AMS: { PEK: 1215, DXB: 878, FRA: 270, LON: 270, PAR: 270, MAD: 540, IST: 810, SAO: 1890 },
  DFW: { ATL: 270, PEK: 1553, DXB: 1620, LAX: 270, LON: 1620, SAO: 1350 },
  CAN: { PEK: 270, DXB: 878 },
  SAO: { ATL: 1215, PEK: 2295, DXB: 1890, TYO: 2160, LAX: 1620, FRA: 1890, LON: 1890, PAR: 1890, SIN: 2295, MAD: 1620, DFW: 1350, AMS: 1890 }
};

// Economy pricing (typically 60% of first class)
const ECONOMY_MULTIPLIER = 0.6;

export function getFirstClassPrice(origin, destination) {
  if (!FIRST_CLASS_PRICES[origin]) {
    return null;
  }
  const price = FIRST_CLASS_PRICES[origin][destination];
  return price !== undefined ? price : null;
}

export function getEconomyPrice(origin, destination) {
  const firstClassPrice = getFirstClassPrice(origin, destination);
  return firstClassPrice ? Math.round(firstClassPrice * ECONOMY_MULTIPLIER) : null;
}

export function getPrice(origin, destination, seatClass = "ECONOMY") {
  if (seatClass === "FIRST" || seatClass === "FIRST_CLASS") {
    return getFirstClassPrice(origin, destination);
  }
  return getEconomyPrice(origin, destination);
}

/**
 * Calculate total price for a multi-segment flight (with stops)
 * @param {Array} segments - Array of {origin, destination} objects
 * @param {string} seatClass - Seat class (ECONOMY or FIRST)
 * @returns {number|null} Total price or null if any segment not found
 */
export function calculateMultiSegmentPrice(segments, seatClass = "ECONOMY") {
  if (!segments || segments.length === 0) {
    return null;
  }

  let totalPrice = 0;
  for (const segment of segments) {
    const segmentPrice = getPrice(segment.origin, segment.destination, seatClass);
    if (segmentPrice === null) {
      return null; // If any segment is not found, return null
    }
    totalPrice += segmentPrice;
  }

  return totalPrice;
}

/**
 * Find connecting flight options between two cities
 * Looks for intermediate airports that connect both routes
 * @param {string} origin
 * @param {string} destination
 * @returns {Array} Array of connection options with intermediate city
 */
export function findConnections(origin, destination) {
  const connections = [];

  // Check if direct route exists
  const directPrice = getFirstClassPrice(origin, destination);
  if (directPrice) {
    connections.push({
      type: "direct",
      segments: [{ origin, destination }],
      intermediate: null,
      firstClassPrice: directPrice,
      economyPrice: getEconomyPrice(origin, destination),
      stops: 0
    });
  }

  // Find connecting routes through intermediate airports
  const originDestinations = FIRST_CLASS_PRICES[origin];
  if (originDestinations) {
    for (const intermediate in originDestinations) {
      const price1 = originDestinations[intermediate];
      const intermediateDestinations = FIRST_CLASS_PRICES[intermediate];
      
      if (intermediateDestinations && intermediateDestinations[destination]) {
        const price2 = intermediateDestinations[destination];
        connections.push({
          type: "connecting",
          segments: [
            { origin, destination: intermediate },
            { origin: intermediate, destination }
          ],
          intermediate,
          firstClassPrice: price1 + price2,
          economyPrice: Math.round((price1 + price2) * ECONOMY_MULTIPLIER),
          stops: 1
        });
      }
    }
  }

  // Sort by total price (direct first, then by price)
  connections.sort((a, b) => {
    if (a.type === "direct") return -1;
    if (b.type === "direct") return 1;
    return (a.firstClassPrice || 0) - (b.firstClassPrice || 0);
  });

  return connections;
}

export function getAllAirportCodes() {
  return Object.keys(FIRST_CLASS_PRICES);
}
