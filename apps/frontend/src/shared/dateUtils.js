/**
 * Utilities for date filtering and validation.
 */

/**
 * Get today's date at 00:00:00
 */
export function getTodayUTC() {
  const now = new Date();
  return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
}

/**
 * Check if a date (UTC milliseconds) is in the past
 */
export function isDateInPast(utcMs) {
  if (!utcMs) return false;
  const flightDate = new Date(utcMs);
  const today = getTodayUTC();
  return flightDate < today;
}

/**
 * Get minimum date for date input (today)
 * Returns ISO string (YYYY-MM-DD)
 */
export function getMinDateForDateInput() {
  const today = getTodayUTC();
  return today.toISOString().split("T")[0];
}

/**
 * Filter flights removing those with dates in the past
 */
export function filterOutPastFlights(flights) {
  if (!Array.isArray(flights)) return [];
  return flights.filter(flight => !isDateInPast(flight.scheduledDepartureUtcMs));
}

/**
 * Format UTC milliseconds to readable date string
 */
export function formatFlightDate(utcMs, locale = "es-ES") {
  if (!utcMs) return "N/A";
  const date = new Date(utcMs);
  return date.toLocaleString(locale, {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}
