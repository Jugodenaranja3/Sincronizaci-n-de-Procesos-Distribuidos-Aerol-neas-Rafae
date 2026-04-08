import axios from "axios";

const client = axios.create({ baseURL: "" });

export async function apiHealth() {
  const { data } = await client.get("/health");
  return data;
}
