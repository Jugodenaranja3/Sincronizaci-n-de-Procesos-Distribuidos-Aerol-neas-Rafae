import axios from "axios";

const defaultBaseUrl = import.meta.env.VITE_API_BASE_URL || "/api/v1";
const nodeUrls = {
  NODE_1: import.meta.env.VITE_NODE_1_URL || "http://127.0.0.1:8001/api/v1",
  NODE_2: import.meta.env.VITE_NODE_2_URL || "http://127.0.0.1:8002/api/v1",
  NODE_3: import.meta.env.VITE_NODE_3_URL || "http://127.0.0.1:8003/api/v1",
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

export async function apiGenerateFlights(payload) {
  try {
    const { data } = await client.post("/flights/generate", payload);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al generar vuelos" }] };
  }
}

export async function apiCancelReservation(reservationId) {
  try {
    const { data } = await client.post(`/reservations/${reservationId}/cancel`);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al anular reserva" }] };
  }
}

export async function apiCancelTicket(ticketId) {
  try {
    const { data } = await client.post(`/tickets/${ticketId}/cancel`);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al anular ticket" }] };
  }
}

export async function apiGeneratePDF(ticketId) {
  try {
    const response = await client.get(`/tickets/${ticketId}/pdf`, {
      responseType: 'blob'
    });
    
    // Create a blob URL and trigger download
    const blob = new Blob([response.data], { type: 'application/pdf' });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `ticket_${ticketId}.pdf`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.URL.revokeObjectURL(url);
    
    return { success: true, message: "PDF descargado" };
  } catch (error) {
    console.error("PDF generation error:", error);
    return { success: false, errors: [{ message: "Error al generar PDF" }] };
  }
}

export async function apiGetTicketReceipt(ticketId) {
  try {
    const { data } = await client.get(`/tickets/${ticketId}/receipt`);
    return data;
  } catch (error) {
    return { success: false, errors: [{ message: "Error al obtener recibo" }] };
  }
}
