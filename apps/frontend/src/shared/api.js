import axios from "axios";

const defaultBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";
const nodeUrls = {
  NODE_1: import.meta.env.VITE_NODE_1_URL || defaultBaseUrl,
  NODE_2: import.meta.env.VITE_NODE_2_URL || defaultBaseUrl,
  NODE_3: import.meta.env.VITE_NODE_3_URL || defaultBaseUrl,
};
const client = axios.create({ baseURL: defaultBaseUrl });

export function setApiBaseUrl(node) {
  client.defaults.baseURL = nodeUrls[node] || defaultBaseUrl;
}

export async function apiHealth() {
  try {
    const { data } = await client.get("/health");
    return data;
  } catch (error) {
    return {
      error: true,
      message: error?.response?.data?.message || error?.message || "No se puede conectar al backend",
    };
  }
}

export async function apiSearchFlights(params) {
  try {
    const { data } = await client.get("/flights/search", { params });
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al buscar vuelos" }] };
  }
}

export async function apiGetFlight(flightId) {
  try {
    const { data } = await client.get(`/flights/${flightId}`);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al obtener vuelo" }] };
  }
}

export async function apiGetSeats(flightId) {
  try {
    const { data } = await client.get(`/flights/${flightId}/seats`);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al obtener asientos" }] };
  }
}

export async function apiCreateReservation(payload) {
  try {
    const { data } = await client.post("/reservations", payload);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al crear reserva" }] };
  }
}

export async function apiPurchaseTicket(payload) {
  try {
    const { data } = await client.post("/tickets/purchase", payload);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al comprar ticket" }] };
  }
}

export async function apiGetPassengerByPassport(passportNumber) {
  try {
    const { data } = await client.get(`/passengers/by-passport`, { params: { passportNumber } });
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al obtener pasajero" }] };
  }
}

export async function apiListAirports() {
  try {
    const { data } = await client.get("/airports");
    return data;
  } catch (error) {
    const message =
      error?.response?.data?.message ||
      error?.message ||
      "Error al obtener aeropuertos";
    return { success: false, errors: [{ message }] };
  }
}

export async function apiGetOptimalRoutes(origin, destination) {
  try {
    const { data } = await client.get("/routes/optimal", { params: { origin, destination } });
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al obtener rutas óptimas" }] };
  }
}
