import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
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
      <nav>
        <Link to="/sales" style={{ color: "#003366", textDecoration: "none", fontWeight: "bold" }}>Ir a Ventas de Pasajes</Link>
      </nav>
      <pre style={{ background: "#f4f4f4", padding: "1rem" }}>
        {health ? JSON.stringify(health, null, 2) : "Cargando /health…"}
      </pre>
    </main>
  );
}

