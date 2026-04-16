import { useEffect, useState } from "react";
import axios from "axios";
import {
  apiHealth,
  fetchDashboardSummary,
  fetchDashboardFlights,
  fetchFlightDetail,
  fetchFlightSeats,
  fetchFlightPassengers,
  fetchFlightSeatAssignments,
  fetchEntryCityAnalytics,
  fetchSyncMetrics,
  fetchNodeHealth,
  fetchFlightStatusBreakdown,
  fetchDashboardTickets,
  fetchDashboardMatrixRoutes,
  fetchDashboardInputsOverview,
} from "./dashboardApi.js";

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

export function useDashboardFlights(initialPageSize = 20, initialOnlyWithSeats = false) {
  const [params, setParams] = useState({ page: 1, pageSize: initialPageSize, onlyWithSeats: initialOnlyWithSeats, search: "" });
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
  }, [params.page, params.pageSize, params.onlyWithSeats, params.search]);

  return {
    ...state,
    page: params.page,
    pageSize: params.pageSize,
    onlyWithSeats: params.onlyWithSeats,
    search: params.search,
    setPage: (page) => setParams((prev) => ({ ...prev, page })),
    setPageSize: (pageSize) => setParams((prev) => ({ ...prev, pageSize, page: 1 })),
    setOnlyWithSeats: (onlyWithSeats) => setParams((prev) => ({ ...prev, onlyWithSeats, page: 1 })),
    setSearch: (search) => setParams((prev) => ({ ...prev, search, page: 1 })),
  };
}

export function useFlightDetail(flightId) {
  const [state, setState] = useState({
    loading: false,
    error: null,
    detail: null,
    seats: null,
    passengers: null,
    seatAssignments: null,
  });

  useEffect(() => {
    if (!flightId) {
      setState({ loading: false, error: null, detail: null, seats: null, passengers: null, seatAssignments: null });
      return;
    }

    let cancelled = false;
    setState({ loading: true, error: null, detail: null, seats: null, passengers: null, seatAssignments: null });

    async function loadAll() {
      try {
        const [detailEnv, seatsEnv, passengersEnv, seatAssignmentsEnv] = await Promise.all([
          fetchFlightDetail(client, flightId),
          fetchFlightSeats(client, flightId),
          fetchFlightPassengers(client, flightId),
          fetchFlightSeatAssignments(client, flightId),
        ]);

        if (cancelled) return;

        if (!detailEnv.success || !seatsEnv.success || !passengersEnv.success || !seatAssignmentsEnv.success) {
          const message =
            detailEnv.message ||
            seatsEnv.message ||
            passengersEnv.message ||
            seatAssignmentsEnv.message ||
            "Error en detalle de vuelo";
          setState({ loading: false, error: message, detail: null, seats: null, passengers: null, seatAssignments: null });
          return;
        }

        setState({
          loading: false,
          error: null,
          detail: detailEnv.data,
          seats: seatsEnv.data,
          passengers: passengersEnv.data,
          seatAssignments: seatAssignmentsEnv.data,
        });
      } catch (err) {
        if (cancelled) return;
        setState({
          loading: false,
          error: err.message || "Error de red",
          detail: null,
          seats: null,
          passengers: null,
          seatAssignments: null,
        });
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

export function useNodeHealth() {
  const [state, setState] = useState({ loading: true, error: null, nodes: [] });

  useEffect(() => {
    let cancelled = false;

    fetchNodeHealth(client)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", nodes: [] });
          return;
        }
        setState({ loading: false, error: null, nodes: envelope.data || [] });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", nodes: [] });
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}

export function useFlightStatusBreakdown() {
  const [state, setState] = useState({ loading: true, error: null, items: [] });

  useEffect(() => {
    let cancelled = false;

    fetchFlightStatusBreakdown(client)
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
  }, []);

  return state;
}

export function useDashboardTickets(initialPageSize = 25) {
  const [params, setParams] = useState({ page: 1, pageSize: initialPageSize, status: "" });
  const [state, setState] = useState({ loading: true, error: null, items: [], meta: null });

  useEffect(() => {
    let cancelled = false;

    fetchDashboardTickets(client, params)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", items: [], meta: null });
          return;
        }
        setState({ loading: false, error: null, items: envelope.data || [], meta: envelope.meta || null });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", items: [], meta: null });
      });

    return () => {
      cancelled = true;
    };
  }, [params.page, params.pageSize, params.status]);

  return {
    ...state,
    page: params.page,
    pageSize: params.pageSize,
    status: params.status,
    setPage: (page) => setParams((prev) => ({ ...prev, page })),
    setStatus: (status) => setParams((prev) => ({ ...prev, status, page: 1 })),
  };
}

export function useDashboardMatrixRoutes(initialPageSize = 40) {
  const [params, setParams] = useState({ page: 1, pageSize: initialPageSize });
  const [state, setState] = useState({ loading: true, error: null, items: [], meta: null });

  useEffect(() => {
    let cancelled = false;

    fetchDashboardMatrixRoutes(client, params)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", items: [], meta: null });
          return;
        }
        setState({ loading: false, error: null, items: envelope.data || [], meta: envelope.meta || null });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", items: [], meta: null });
      });

    return () => {
      cancelled = true;
    };
  }, [params.page, params.pageSize]);

  return {
    ...state,
    page: params.page,
    pageSize: params.pageSize,
    setPage: (page) => setParams((prev) => ({ ...prev, page })),
  };
}

export function useDashboardInputsOverview() {
  const [state, setState] = useState({ loading: true, error: null, overview: null });

  useEffect(() => {
    let cancelled = false;

    fetchDashboardInputsOverview(client)
      .then((envelope) => {
        if (cancelled) return;
        if (!envelope.success) {
          setState({ loading: false, error: envelope.message || "Error de backend", overview: null });
          return;
        }
        setState({ loading: false, error: null, overview: envelope.data || null });
      })
      .catch((err) => {
        if (cancelled) return;
        setState({ loading: false, error: err.message || "Error de red", overview: null });
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
