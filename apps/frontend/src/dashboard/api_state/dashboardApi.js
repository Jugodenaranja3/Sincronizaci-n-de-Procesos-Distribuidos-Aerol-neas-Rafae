import { apiHealth } from "../../shared/api.js";

// En este archivo se concentran las llamadas HTTP específicas del dashboard.
// El cliente Axios se crea con baseURL "/api/v1"; aquí sólo usamos rutas relativas
// como "/dashboard/summary" para evitar prefijos duplicados tipo "api/api/v1".

async function handleResponse(promise) {
  const { data } = await promise;
  // Envelope estándar: success, message, data, meta, errors
  return data;
}

export async function fetchDashboardSummary(client) {
  // GET /api/v1/dashboard/summary
  const response = await handleResponse(client.get("/dashboard/summary"));
  return response;
}

export async function fetchDashboardFlights(client, { limit = 50, onlyWithSeats = true } = {}) {
  // GET /api/v1/dashboard/flights?limit=50&onlyWithSeats=true
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  params.set("onlyWithSeats", onlyWithSeats ? "true" : "false");

  const response = await handleResponse(
    client.get(`/dashboard/flights?${params.toString()}`)
  );
  return response;
}

export async function fetchFlightDetail(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  const response = await handleResponse(
    client.get(`/flights/${encodeURIComponent(flightId)}`)
  );
  return response;
}

export async function fetchFlightSeats(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  const response = await handleResponse(
    client.get(`/flights/${encodeURIComponent(flightId)}/seats`)
  );
  return response;
}

export async function fetchFlightPassengers(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  const response = await handleResponse(
    client.get(`/flights/${encodeURIComponent(flightId)}/passengers`)
  );
  return response;
}

// --- Nuevos endpoints de analytics / flota / sync ---

export async function fetchEntryCityAnalytics(client, { limit = 10 } = {}) {
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  const response = await handleResponse(
    client.get(`/dashboard/entry-city?${params.toString()}`)
  );
  return response;
}

export async function fetchFleetOverview(client) {
  const response = await handleResponse(client.get("/dashboard/fleet"));
  return response;
}

export async function fetchSyncMetrics(client) {
  const response = await handleResponse(client.get("/dashboard/sync-metrics"));
  return response;
}

// Reexport opcional de /health para la sección técnica del dashboard.
export { apiHealth };
