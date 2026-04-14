import { useEffect, useState } from "react";
import axios from "axios";
import {
  apiHealth,
  fetchDashboardSummary,
  fetchDashboardFlights,
  fetchFlightDetail,
  fetchFlightSeats,
  fetchFlightPassengers,
  fetchEntryCityAnalytics,
  fetchSyncMetrics,
} from "./dashboardApi.js";

// Cliente Axios compartido para el dashboard.
// Apunta al proxy "/api" de Vite y fija "/v1" como prefijo de API.
const client = axios.create({ baseURL: "/api/v1" });

export function useDashboardSummary() {
  const [state, setState] = useState({ loading: true, error: null, summary: null });

  useEffect(() => {
    let cancelled = false;

    fetchDashboardSummary(client)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", summary: null });
          return;
        }
        setState({ loading: false, error: null, summary: envelope.data });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", summary: null });
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}

export function useEntryCityAnalytics(initialLimit = 5) {
  const [state, setState] = useState({ loading: true, error: null, items: [] });

  useEffect(() => {
    let cancelled = false;

    fetchEntryCityAnalytics(client, { limit: initialLimit })
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", items: [] });
          return;
        }
        setState({ loading: false, error: null, items: envelope.data || [] });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", items: [] });
      });

    return () => {
      cancelled = true;
    };
  }, [initialLimit]);

  return state;
}

export function useSyncMetrics() {
  const [state, setState] = useState({ loading: true, error: null, metrics: null });

  useEffect(() => {
    let cancelled = false;

    fetchSyncMetrics(client)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", metrics: null });
          return;
        }
        setState({ loading: false, error: null, metrics: envelope.data });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", metrics: null });
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}

export function useDashboardFlights(initialLimit = 50, initialOnlyWithSeats = true) {
  const [params, setParams] = useState({ limit: initialLimit, onlyWithSeats: initialOnlyWithSeats });
  const [state, setState] = useState({ loading: true, error: null, flights: [], meta: null });

  useEffect(() => {
    let cancelled = false;

    fetchDashboardFlights(client, params)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", flights: [], meta: null });
          return;
        }
        setState({ loading: false, error: null, flights: envelope.data || [], meta: envelope.meta || null });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", flights: [], meta: null });
      });

    return () => {
      cancelled = true;
    };
  }, [params.limit, params.onlyWithSeats]);

  return {
    ...state,
    setLimit: (limit) => setParams((prev) => ({ ...prev, limit })),
    setOnlyWithSeats: (onlyWithSeats) => setParams((prev) => ({ ...prev, onlyWithSeats })),
  };
}

export function useFlightDetail(flightId) {
  const [state, setState] = useState({ loading: false, error: null, detail: null, seats: null, passengers: null });

  useEffect(() => {
    if (!flightId) {
      setState({ loading: false, error: null, detail: null, seats: null, passengers: null });
      return;
    }

    let cancelled = false;
    setState({ loading: true, error: null, detail: null, seats: null, passengers: null });

    async function loadAll() {
      try {
        const [detailEnv, seatsEnv, passengersEnv] = await Promise.all([
          fetchFlightDetail(client, flightId),
          fetchFlightSeats(client, flightId),
          fetchFlightPassengers(client, flightId),
        ]);

        if (cancelled) return;

        if (!detailEnv.success || !seatsEnv.success || !passengersEnv.success) {
          const message =
            detailEnv.message || seatsEnv.message || passengersEnv.message || "Error en detalle de vuelo";
          setState({ loading: false, error: message, detail: null, seats: null, passengers: null });
          return;
        }

        setState({
          loading: false,
          error: null,
          detail: detailEnv.data,
          seats: seatsEnv.data,
          passengers: passengersEnv.data,
        });
      } catch (err) {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", detail: null, seats: null, passengers: null });
      }
    }

    loadAll();

    return () => {
      cancelled = true;
    };
  }, [flightId]);

  return state;
}

export function useTechnicalHealth() {
  const [state, setState] = useState({ loading: true, error: null, health: null });

  useEffect(() => {
    let cancelled = false;
    apiHealth()
      .then((data) => {
        if (cancelled) return;
        setState({ loading: false, error: null, health: data });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", health: null });
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
