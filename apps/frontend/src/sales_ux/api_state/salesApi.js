import axios from "axios";

const client = axios.create({ baseURL: "/api/v1" });

async function handleResponse(promise) {
  const { data } = await promise;
  return data;
}

export async function searchFlights({ origin, destination, limit = 20 }) {
  const params = new URLSearchParams();
  if (origin) params.set("origin", origin);
  if (destination) params.set("destination", destination);
  params.set("limit", String(limit));
  return handleResponse(client.get(`/flights/search?${params.toString()}`));
}

export async function getOptimalRoutes({ origin, destination }) {
  const params = new URLSearchParams();
  params.set("origin", String(origin || "").trim().toUpperCase());
  params.set("destination", String(destination || "").trim().toUpperCase());
  return handleResponse(client.get(`/routes/optimal?${params.toString()}`));
}

export async function getFlightDetail(flightId) {
  return handleResponse(client.get(`/flights/${encodeURIComponent(flightId)}`));
}

export async function getFlightSeats(flightId) {
  return handleResponse(client.get(`/flights/${encodeURIComponent(flightId)}/seats`));
}

export async function reserveSeat(payload) {
  return handleResponse(client.post("/reservations", payload));
}

export async function purchaseTicket(payload) {
  return handleResponse(client.post("/tickets/purchase", payload));
}

export async function cancelReservation(reservationId) {
  return handleResponse(client.post(`/reservations/${encodeURIComponent(reservationId)}/cancel`));
}
