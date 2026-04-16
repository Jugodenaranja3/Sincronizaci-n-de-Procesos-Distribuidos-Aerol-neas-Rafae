import { useEffect, useMemo, useState } from "react";
import {
  getOptimalRoutes,
  searchFlights,
  getFlightDetail,
  getFlightSeats,
  reserveSeat,
  purchaseTicket,
  cancelReservation,
} from "./salesApi.js";

function isFutureOrUpcoming(flight) {
  if (!flight?.scheduledDepartureUtcMs) return true;
  return Number(flight.scheduledDepartureUtcMs) >= Date.now() - 60 * 60 * 1000;
}

function flightSorter(a, b) {
  const at = Number(a?.scheduledDepartureUtcMs || 0);
  const bt = Number(b?.scheduledDepartureUtcMs || 0);
  return at - bt;
}

export function useSalesRoutePlanning() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [itineraries, setItineraries] = useState([]);

  async function runSearch({ origin, destination, limitPerSegment = 8 }) {
    const cleanedOrigin = String(origin || "").trim().toUpperCase();
    const cleanedDestination = String(destination || "").trim().toUpperCase();

    if (!cleanedOrigin || !cleanedDestination) {
      setError("Debes ingresar origen y destino");
      setItineraries([]);
      return;
    }
    if (cleanedOrigin === cleanedDestination) {
      setError("Origen y destino no pueden ser iguales");
      setItineraries([]);
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const routeEnvelope = await getOptimalRoutes({ origin: cleanedOrigin, destination: cleanedDestination });
      if (!routeEnvelope.success) {
        setError(routeEnvelope.message || "No se pudieron calcular rutas");
        setItineraries([]);
        return;
      }

      const variants = routeEnvelope.data?.routes || [];
      const itinerariesWithFlights = await Promise.all(
        variants.map(async (variant) => {
          const segments = variant.segments || [];

          const segmentResults = await Promise.all(
            segments.map(async (segment) => {
              const flightsEnvelope = await searchFlights({
                origin: segment.originAirportCode,
                destination: segment.destinationAirportCode,
                limit: limitPerSegment,
              });

              if (!flightsEnvelope.success) {
                return {
                  ...segment,
                  flights: [],
                  error: flightsEnvelope.message || "Sin respuesta de vuelos",
                };
              }

              const flights = (flightsEnvelope.data || [])
                .filter((f) => f.status === "SCHEDULED")
                .filter(isFutureOrUpcoming)
                .sort(flightSorter);

              return {
                ...segment,
                flights,
                error: null,
              };
            })
          );

          const hasFlightsForAllSegments = segmentResults.every((s) => s.flights.length > 0);

          return {
            criterion: variant.criterion,
            totalCost: variant.totalCost,
            totalFirstClassCost: variant.totalFirstClassCost,
            totalTimeMinutes: variant.totalTimeMinutes,
            segments: segmentResults,
            hasFlightsForAllSegments,
          };
        })
      );

      setItineraries(itinerariesWithFlights);
    } catch (err) {
      setError(err.message || "Error de red");
      setItineraries([]);
    } finally {
      setLoading(false);
    }
  }

  return {
    loading,
    error,
    itineraries,
    runSearch,
  };
}

export function useFlightSeatSelection(flightId) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [flight, setFlight] = useState(null);
  const [seats, setSeats] = useState([]);

  useEffect(() => {
    if (!flightId) {
      setFlight(null);
      setSeats([]);
      setError(null);
      setLoading(false);
      return;
    }

    let cancelled = false;
    async function loadData() {
      setLoading(true);
      setError(null);
      try {
        const [flightEnv, seatsEnv] = await Promise.all([
          getFlightDetail(flightId),
          getFlightSeats(flightId),
        ]);

        if (cancelled) return;
        if (!flightEnv.success || !seatsEnv.success) {
          setError(flightEnv.message || seatsEnv.message || "Error cargando vuelo");
          setFlight(null);
          setSeats([]);
          return;
        }

        setFlight(flightEnv.data || null);
        setSeats(seatsEnv.data || []);
      } catch (err) {
        if (cancelled) return;
        setError(err.message || "Error de red");
        setFlight(null);
        setSeats([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadData();
    return () => {
      cancelled = true;
    };
  }, [flightId]);

  const availableSeats = useMemo(
    () => seats.filter((s) => s.seatState === "AVAILABLE"),
    [seats]
  );

  async function reserve(payload) {
    const envelope = await reserveSeat(payload);
    return envelope;
  }

  async function purchase(payload) {
    const envelope = await purchaseTicket(payload);
    return envelope;
  }

  async function cancel(reservationId) {
    const envelope = await cancelReservation(reservationId);
    return envelope;
  }

  return {
    loading,
    error,
    flight,
    seats,
    availableSeats,
    reserve,
    purchase,
    cancel,
  };
}
