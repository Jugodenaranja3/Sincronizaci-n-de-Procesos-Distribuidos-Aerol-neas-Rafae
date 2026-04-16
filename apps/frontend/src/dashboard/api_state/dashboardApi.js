import { apiHealth } from "../../shared/api.js";

async function handleResponse(promise) {
  const { data } = await promise;
  return data;
}

export async function fetchDashboardSummary(client) {
  return handleResponse(client.get("/dashboard/summary"));
}

export async function fetchDashboardFlights(
  client,
  { page = 1, pageSize = 50, onlyWithSeats = true, search = "" } = {}
) {
  const params = new URLSearchParams();
  params.set("page", String(page));
  params.set("pageSize", String(pageSize));
  params.set("onlyWithSeats", onlyWithSeats ? "true" : "false");
  if (search && String(search).trim()) params.set("search", String(search).trim());

  return handleResponse(client.get(`/dashboard/flights?${params.toString()}`));
}

export async function fetchFlightDetail(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  return handleResponse(client.get(`/flights/${encodeURIComponent(flightId)}`));
}

export async function fetchFlightSeats(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  return handleResponse(client.get(`/flights/${encodeURIComponent(flightId)}/seats`));
}

export async function fetchFlightPassengers(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  return handleResponse(client.get(`/flights/${encodeURIComponent(flightId)}/passengers`));
}

export async function fetchFlightSeatAssignments(client, flightId) {
  if (!flightId) throw new Error("flightId is required");
  return handleResponse(client.get(`/flights/${encodeURIComponent(flightId)}/seat-assignments`));
}

export async function fetchEntryCityAnalytics(client, { limit = 10 } = {}) {
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  return handleResponse(client.get(`/dashboard/entry-city?${params.toString()}`));
}

export async function fetchFleetOverview(client) {
  return handleResponse(client.get("/dashboard/fleet"));
}

export async function fetchSyncMetrics(client) {
  return handleResponse(client.get("/dashboard/sync-metrics"));
}

export async function fetchNodeHealth(client) {
  return handleResponse(client.get("/dashboard/node-health"));
}

export async function fetchFlightStatusBreakdown(client) {
  return handleResponse(client.get("/dashboard/status-breakdown"));
}

export async function fetchDashboardTickets(client, { page = 1, pageSize = 25, status = "" } = {}) {
  const params = new URLSearchParams();
  params.set("page", String(page));
  params.set("pageSize", String(pageSize));
  if (status) params.set("status", status);
  return handleResponse(client.get(`/dashboard/tickets?${params.toString()}`));
}

export async function fetchDashboardMatrixRoutes(client, { page = 1, pageSize = 40 } = {}) {
  const params = new URLSearchParams();
  params.set("page", String(page));
  params.set("pageSize", String(pageSize));
  return handleResponse(client.get(`/dashboard/matrix-routes?${params.toString()}`));
}

export async function fetchDashboardInputsOverview(client) {
  return handleResponse(client.get("/dashboard/inputs-overview"));
}

export { apiHealth };
