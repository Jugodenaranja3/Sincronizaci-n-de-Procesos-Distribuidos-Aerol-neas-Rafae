import axios from "axios";

const client = axios.create({ baseURL: "" });

export async function apiHealth() {
  try {
    const { data } = await client.get("/health");
    return data;
  } catch (error) {
    // Mock response when backend is not available
    return {
      nodeId: "mock-node",
      postgres: null,
      mongo: false,
      publicRoutesLoaded: true,
      internalRoutesLoaded: true,
      note: "Backend no disponible - usando datos simulados"
    };
  }
}
