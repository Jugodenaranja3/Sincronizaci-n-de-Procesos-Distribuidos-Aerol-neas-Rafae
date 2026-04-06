import { useEffect, useState } from "react";
import { apiHealth } from "./shared/api.js";

export default function App() {
  const [health, setHealth] = useState(null);

  useEffect(() => {
    apiHealth().then(setHealth).catch(() => setHealth({ error: true }));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui", padding: "2rem" }}>
      <h1>Aerolíneas Rafael Pabón</h1>
      <p>Frontend base (Fase 2 ampliará dashboard y ventas).</p>
      <pre style={{ background: "#f4f4f4", padding: "1rem" }}>
        {health ? JSON.stringify(health, null, 2) : "Cargando /health…"}
      </pre>
    </main>
  );
}
