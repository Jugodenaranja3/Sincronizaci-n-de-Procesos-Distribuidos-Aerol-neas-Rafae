/**
 * Flight cache system: stores generated flights by origin+destination pair.
 * Allows users to see previously generated flights when they search the same route.
 */

const CACHE_KEY = "ARP_FLIGHT_CACHE";
const CACHE_DURATION_MS = 24 * 60 * 60 * 1000; // 24 hours

export function getCachedFlights(origin, destination, departureDate) {
  try {
    const cache = JSON.parse(localStorage.getItem(CACHE_KEY) || "{}");
    const key = `${origin}|${destination}|${departureDate || "any"}`;
    const cached = cache[key];
    
    if (!cached) return null;
    
    if (Date.now() - cached.timestamp > CACHE_DURATION_MS) {
      delete cache[key];
      localStorage.setItem(CACHE_KEY, JSON.stringify(cache));
      return null;
    }
    
    return cached.flights;
  } catch (e) {
    console.error("Error reading flight cache:", e);
    return null;
  }
}

export function setCachedFlights(origin, destination, flights, departureDate) {
  try {
    if (!Array.isArray(flights) || flights.length === 0) {
      return;
    }
    const cache = JSON.parse(localStorage.getItem(CACHE_KEY) || "{}");
    const key = `${origin}|${destination}|${departureDate || "any"}`;
    cache[key] = {
      flights,
      timestamp: Date.now(),
    };
    localStorage.setItem(CACHE_KEY, JSON.stringify(cache));
  } catch (e) {
    console.error("Error writing flight cache:", e);
  }
}

export function clearFlightCache() {
  try {
    localStorage.removeItem(CACHE_KEY);
  } catch (e) {
    console.error("Error clearing flight cache:", e);
  }
}

export function hasCachedFlights(origin, destination) {
  return getCachedFlights(origin, destination) !== null;
}
