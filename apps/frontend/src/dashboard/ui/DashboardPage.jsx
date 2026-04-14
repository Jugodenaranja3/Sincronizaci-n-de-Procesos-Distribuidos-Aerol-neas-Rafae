import { useState, useMemo } from "react";
import {
  useDashboardSummary,
  useDashboardFlights,
  useFlightDetail,
  useTechnicalHealth,
  useEntryCityAnalytics,
  useSyncMetrics,
} from "../api_state/dashboardState.js";
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  Legend,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts";

// Paleta de colores para gráficos
const COLORS = ["#38bdf8", "#818cf8", "#34d399", "#fbbf24", "#f87171", "#c084fc", "#f472b6"];

function formatNumber(value) {
  if (value == null) return "-";
  return new Intl.NumberFormat("es-ES").format(value);
}

function formatDateTime(ms) {
  if (!ms) return "-";
  try {
    return new Date(ms).toLocaleString("es-ES");
  } catch {
    return String(ms);
  }
}

function KpiCard({ label, value, accent }) {
  let valColor = "#fff";
  if (accent === "#15803d") valColor = "var(--color-success)";
  else if (accent === "#a16207") valColor = "var(--color-warning)";
  else if (accent === "#0369a1") valColor = "var(--color-info)";
  else if (accent === "#b45309") valColor = "var(--color-danger)";
  else if (accent === "#0f766e") valColor = "var(--color-primary)";

  return (
    <div className="dashboard-card dashboard-kpi-card">
      <div className="dashboard-kpi-label">{label}</div>
      <div className="dashboard-kpi-value" style={{ color: valColor }}>
        {value}
      </div>
    </div>
  );
}

function SummarySection() {
  const { loading, error, summary } = useDashboardSummary();

  return (
    <section style={{ marginBottom: "1.5rem" }}>
      <h2 className="dashboard-section-title" style={{ marginBottom: "0.75rem" }}>Resumen Operativo</h2>
      {loading && <p>Cargando resumen…</p>}
      {error && !loading && (
        <p style={{ color: "var(--color-danger)" }}>Error al cargar resumen: {error}</p>
      )}
      {!loading && !error && summary && (
        <div className="dashboard-kpi-grid">
          <KpiCard label="Vuelos totales" value={formatNumber(summary.totalFlights)} />
          <KpiCard label="Vuelos sin asien." value={formatNumber(summary.flightsWithoutSeats)} />
          <KpiCard label="Total Asientos" value={formatNumber(summary.totalSeats)} />
          <KpiCard label="Asientos Disp." value={formatNumber(summary.seatsAvailable)} accent="#15803d" />
          <KpiCard label="Asien. Rsvr" value={formatNumber(summary.seatsReserved)} accent="#a16207" />
          <KpiCard label="Asientos Vend." value={formatNumber(summary.seatsSold)} accent="#0369a1" />
          <KpiCard label="Pend. (asiento)" value={formatNumber(summary.seatsRefundPending)} accent="#b45309" />
          <KpiCard label="Reembol. (a)" value={formatNumber(summary.seatsRefundedAvailable)} accent="#0f766e" />
          <KpiCard label="Total Tickets" value={formatNumber(summary.totalTickets)} />
          <KpiCard label="Tickets Pagados" value={formatNumber(summary.ticketsPaid)} accent="#15803d" />
          <KpiCard label="Pend. (tkt)" value={formatNumber(summary.ticketsRefundPending)} accent="#b45309" />
          <KpiCard label="Reembol. (t)" value={formatNumber(summary.ticketsRefunded)} accent="#0f766e" />
        </div>
      )}
    </section>
  );
}

function VisualAnalytics({ flightsState, summaryState }) {
  const { flights } = flightsState;
  const { summary } = summaryState;

  // Transform data for PieChart (Flight Statuses)
  const statusData = useMemo(() => {
    if (!flights || flights.length === 0) return [];
    const counts = flights.reduce((acc, f) => {
      const status = f.status || "UNKNOWN";
      acc[status] = (acc[status] || 0) + 1;
      return acc;
    }, {});
    return Object.keys(counts).map(key => ({ name: key, value: counts[key] }));
  }, [flights]);

  // Seat overview Data for BarChart
  const seatsData = useMemo(() => {
    if (!summary) return [];
    return [
      { name: "Disponibles", Asientos: summary.seatsAvailable, fill: "#4ade80" },
      { name: "Reservados", Asientos: summary.seatsReserved, fill: "#facc15" },
      { name: "Vendidos", Asientos: summary.seatsSold, fill: "#f87171" },
    ];
  }, [summary]);

  if (!flights || flights.length === 0) return null;

  return (
    <section style={{ marginBottom: "1.5rem" }}>
      <h2 className="dashboard-section-title" style={{ marginBottom: "0.75rem" }}>Analíticas Globales</h2>
      
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: "1.5rem" }}>
        
        {/* Gráfico de Estados de Vuelo */}
        <div className="dashboard-card" style={{ padding: "1.25rem" }}>
          <h3 style={{ margin: "0 0 0.5rem", fontSize: "0.95rem", color: "var(--text-main)" }}>Distribución de Estados de Vuelo</h3>
          <div style={{ height: "200px", width: "100%" }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={statusData}
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={75}
                  paddingAngle={5}
                  dataKey="value"
                >
                  {statusData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <RechartsTooltip 
                  contentStyle={{ backgroundColor: "rgba(15, 23, 42, 0.9)", border: "1px solid var(--border-subtle)", borderRadius: "8px", color: "#fff", padding: "8px" }}
                />
                <Legend verticalAlign="bottom" height={24} wrapperStyle={{ fontSize: "0.75rem", color: "var(--text-muted)", paddingTop: "10px" }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Gráfico de Ocupación Global */}
        <div className="dashboard-card" style={{ padding: "1.25rem" }}>
          <h3 style={{ margin: "0 0 0.5rem", fontSize: "0.95rem", color: "var(--text-main)" }}>Ocupación de Asientos Global</h3>
          <div style={{ height: "200px", width: "100%" }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={seatsData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" vertical={false} />
                <XAxis dataKey="name" stroke="var(--text-muted)" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="var(--text-muted)" fontSize={11} tickLine={false} axisLine={false} />
                <RechartsTooltip 
                  cursor={{fill: 'rgba(255,255,255,0.05)'}}
                  contentStyle={{ backgroundColor: "rgba(15, 23, 42, 0.9)", border: "1px solid var(--border-subtle)", borderRadius: "8px", color: "#fff", padding: "8px" }}
                />
                <Bar dataKey="Asientos" radius={[4, 4, 0, 0]} maxBarSize={40}>
                  {seatsData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </section>
  );
}

function FlightsTable({ flightsState, onSelectFlight, selectedFlightId }) {
  const { loading, error, flights } = flightsState;
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 6; // Menos items para un panel más compacto

  const totalPages = Math.ceil((flights?.length || 0) / itemsPerPage);
  const startIndex = (currentPage - 1) * itemsPerPage;
  const currentFlights = flights?.slice(startIndex, startIndex + itemsPerPage) || [];

  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "0.75rem" }}>
        <h2 className="dashboard-section-title" style={{ margin: "0" }}>Panel de Vuelos</h2>
        <span style={{ fontSize: "0.8rem", color: "var(--color-primary)", fontWeight: 600 }}>Total: {flights?.length}</span>
      </div>
      
      {loading && <p>Cargando vuelos…</p>}
      {error && !loading && <p style={{ color: "var(--color-danger)" }}>Error al cargar vuelos: {error}</p>}
      {!loading && !error && flights.length === 0 && <p>No hay vuelos para mostrar.</p>}
      
      {!loading && !error && flights.length > 0 && (
        <div className="dashboard-card dashboard-table-wrapper" style={{ display: "flex", flexDirection: "column", padding: 0 }}>
          <table className="dashboard-table" style={{ fontSize: "0.8rem" }}>
            <thead>
              <tr>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Vuelo</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Ruta</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Salida prog.</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Estado</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Eco (D/R/V)</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>First (D/R/V)</th>
              </tr>
            </thead>
            <tbody>
              {currentFlights.map((f) => {
                const isSelected = selectedFlightId === f.id;
                return (
                  <tr
                    key={f.id}
                    onClick={() => onSelectFlight(f.id)}
                    className={isSelected ? "selected" : ""}
                    style={{ cursor: "pointer" }}
                  >
                    <td style={{ padding: "0.8rem 1rem", fontWeight: 600, color: "var(--color-primary)" }}>{f.flightCode}</td>
                    <td style={{ padding: "0.8rem 1rem" }}>{f.originAirportCode} <span style={{ opacity: 0.5 }}>→</span> {f.destinationAirportCode}</td>
                    <td style={{ padding: "0.8rem 1rem", color: "var(--text-muted)", fontSize: "0.75rem" }}>{formatDateTime(f.scheduledDepartureUtcMs)}</td>
                    <td style={{ padding: "0.8rem 1rem" }}>
                      <span style={{
                        padding: "0.2rem 0.4rem", borderRadius: "4px", fontSize: "0.7rem", fontWeight: "600",
                        background: f.status === "SCHEDULED" ? "rgba(56, 189, 248, 0.15)" : "rgba(255,255,255,0.1)",
                        color: f.status === "SCHEDULED" ? "var(--color-info)" : "inherit"
                      }}>
                        {f.status}
                      </span>
                    </td>
                    <td style={{ padding: "0.8rem 1rem", fontSize: "0.8rem", fontWeight: 500 }}>
                      <span style={{ color: "var(--color-success)" }}>{formatNumber(f.economySeatsAvailable)}</span> / <span style={{ color: "var(--color-warning)" }}>{formatNumber(f.economySeatsReserved)}</span> / <span style={{ color: "var(--color-danger)" }}>{formatNumber(f.economySeatsSold)}</span>
                    </td>
                    <td style={{ padding: "0.8rem 1rem", fontSize: "0.8rem", fontWeight: 500 }}>
                      <span style={{ color: "var(--color-success)" }}>{formatNumber(f.firstClassSeatsAvailable)}</span> / <span style={{ color: "var(--color-warning)" }}>{formatNumber(f.firstClassSeatsReserved)}</span> / <span style={{ color: "var(--color-danger)" }}>{formatNumber(f.firstClassSeatsSold)}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.8rem 1rem", marginTop: "auto", borderTop: "1px solid var(--border-subtle)" }}>
            <span style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
              Viendo {startIndex + 1}-{Math.min(startIndex + itemsPerPage, flights.length)}
            </span>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button 
                onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                disabled={currentPage === 1}
                style={{ 
                  background: currentPage === 1 ? "rgba(255,255,255,0.05)" : "rgba(56, 189, 248, 0.15)",
                  color: currentPage === 1 ? "var(--text-muted)" : "var(--color-primary)",
                  border: "1px solid var(--border-subtle)",
                  padding: "0.3rem 0.6rem", borderRadius: "4px", cursor: currentPage === 1 ? "not-allowed" : "pointer",
                  transition: "var(--transition)", fontSize: "0.8rem", fontWeight: 600
                }}
              >
                Anterior
              </button>
              <button 
                onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                disabled={currentPage === totalPages}
                style={{ 
                  background: currentPage === totalPages ? "rgba(255,255,255,0.05)" : "rgba(56, 189, 248, 0.15)",
                  color: currentPage === totalPages ? "var(--text-muted)" : "var(--color-primary)",
                  border: "1px solid var(--border-subtle)",
                  padding: "0.3rem 0.6rem", borderRadius: "4px", cursor: currentPage === totalPages ? "not-allowed" : "pointer",
                  transition: "var(--transition)", fontSize: "0.8rem", fontWeight: 600
                }}
              >
                Siguiente
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function FlightDetailPanel({ flightId }) {
  const { loading, error, detail, seats, passengers } = useFlightDetail(flightId);

  if (!flightId) {
    return (
      <div className="dashboard-card" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', minHeight: '300px', opacity: 0.5 }}>
        <svg fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" style={{ width: '40px', height: '40px', marginBottom: '1rem' }}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M15.042 21.672L13.684 16.6m0 0l-2.51 2.225.141-.834m1.111-1.391l2.45-2.22m3.65-8.411a3.003 3.003 0 11-4.243-4.242 3.003 3.003 0 014.243 4.242z" />
          <path strokeLinecap="round" strokeLinejoin="round" d="M11.996 15.659A10.015 10.015 0 0012 22a10.015 10.015 0 001.996-6.341M11.996 15.659a10.015 10.015 0 011.996-6.341M8.996 11.659a10.015 10.015 0 011.996-6.341" />
        </svg>
        <p style={{ fontSize: "0.85rem", color: "var(--text-main)", textAlign: 'center' }}>Selecciona un vuelo</p>
      </div>
    );
  }

  return (
    <div className="dashboard-card" style={{ display: "flex", flexDirection: "column", flexGrow: 1 }}>
      <h2 style={{ fontSize: "1.1rem", fontWeight: 600, margin: "0 0 1rem 0", color: "#fff", display: "flex", alignItems: "center", gap: "0.5rem" }}>
        <svg fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" style={{ width: '18px', height: '18px', color: 'var(--color-primary)' }}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m2.25 0H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
        </svg>
        Ingreso
      </h2>
      
      {loading && <p style={{ fontSize: "0.85rem" }}>Cargando detalle…</p>}
      {error && !loading && <p style={{ color: "var(--color-danger)", fontSize: "0.85rem" }}>Error: {error}</p>}
      {!loading && !error && detail && (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          
          <div className="detail-panel-section" style={{ padding: "0.85rem 1rem" }}>
            <h3 style={{ fontSize: "0.9rem", marginBottom: "0.5rem" }}>Información Central</h3>
            <dl className="detail-dl" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.4rem', margin: 0 }}>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Vuelo</dt>
                <dd style={{ color: 'var(--color-primary)', fontSize: '0.95rem', margin: 0 }}>{detail.flightCode}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Ruta</dt>
                <dd style={{ fontSize: '0.95rem', margin: 0 }}>{detail.originAirportCode} <span style={{ opacity: 0.5 }}>→</span> {detail.destinationAirportCode}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Salida</dt>
                <dd style={{ margin: 0, fontSize: "0.85rem" }}>{formatDateTime(detail.scheduledDepartureUtcMs)}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Estado</dt>
                <dd style={{ margin: 0, fontSize: "0.85rem" }}>{detail.status}</dd>
              </div>
            </dl>
          </div>

          <div className="detail-panel-section" style={{ padding: "0.85rem 1rem" }}>
            <h3 style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', fontSize: "0.9rem", marginBottom: "0.5rem" }}>
              Mapa Asientos <span style={{ fontSize: '0.65rem', fontWeight: 'normal', color: 'var(--text-muted)' }}>(máx 30)</span>
            </h3>
            {!seats && <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>Cargando…</p>}
            {seats && seats.length === 0 && <p style={{ fontSize: "0.75rem", color: "var(--text-muted)", margin: 0 }}>No hay registro.</p>}
            {seats && seats.length > 0 && (
              <div className="seat-map-grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(36px, 1fr))", gap: "0.3rem" }}>
                {seats.slice(0, 30).map((s) => (
                  <div
                    key={s.id}
                    className={`seat-box ${s.seatState}`}
                    title={`${s.seatNumber} • ${s.seatClass} • ${s.seatState}`}
                    style={{ padding: "0.3rem 0.1rem" }}
                  >
                    <div className="seat-box-number" style={{ fontSize: "0.7rem", marginBottom: "0" }}>{s.seatNumber}</div>
                    <div className="seat-box-class" style={{ fontSize: "0.5rem" }}>{s.seatClass === 'ECONOMY' ? 'ECO' : '1ST'}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function TechnicalSection() {
  const { loading, error, health } = useTechnicalHealth();
  const { loading: metricsLoading, error: metricsError, metrics } = useSyncMetrics();
  const { loading: citiesLoading, error: citiesError, items: cities } = useEntryCityAnalytics(5);

  return (
    <section className="dashboard-technical-card" style={{ padding: "1.25rem", borderStyle: "solid" }}>
      <h2 className="dashboard-technical-title" style={{ fontSize: "1.05rem", marginBottom: "0.75rem" }}>
        <svg fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" style={{ width: '18px', height: '18px', color: 'var(--color-primary)' }}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 3v1.5M4.5 8.25H3m18 0h-1.5M4.5 12H3m18 0h-1.5m-15 3.75H3m18 0h-1.5M8.25 19.5V21M12 3v1.5m0 15V21m3.75-18v1.5m0 15V21m-9-1.5h10.5a2.25 2.25 0 002.25-2.25V6.75a2.25 2.25 0 00-2.25-2.25H6.75A2.25 2.25 0 004.5 6.75v10.5a2.25 2.25 0 002.25 2.25z" />
        </svg>
        Salud Técnica
      </h2>
      {loading && <p style={{ fontSize: "0.8rem", margin: 0 }}>Consultando…</p>}
      {error && !loading && <p style={{ color: "var(--color-danger)", fontSize: "0.8rem", margin: 0 }}>Error: {error}</p>}
      {!loading && !error && health && (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.1fr) minmax(0,1.1fr)', gap: '0.75rem' }}>
          <div>
            <p style={{ margin: "0 0 0.5rem 0", lineHeight: 1.4, fontSize: "0.8rem" }}>
              <span style={{ color: 'var(--text-main)', fontWeight: 600, display: "block" }}>Bases de Datos</span>
              PG: <span style={{ color: health.postgres ? 'var(--color-success)' : 'var(--color-danger)' }}>{health.postgres ? "OK" : "CAÍDO"}</span><br/>
              MDB: <span style={{ color: health.mongo ? 'var(--color-success)' : 'var(--color-danger)' }}>{health.mongo ? "OK" : "CAÍDO"}</span>
            </p>
            <p style={{ margin: 0, lineHeight: 1.4, fontSize: "0.75rem", opacity: 0.8 }}>
              Timeout: 10s • Refund: 15m
            </p>
          </div>
          <div>
            <p style={{ margin: "0 0 0.35rem 0", lineHeight: 1.4, fontSize: "0.8rem" }}>
              <span style={{ color: 'var(--text-main)', fontWeight: 600, display: "block" }}>Sync local</span>
              {metricsLoading && <span style={{ fontSize: "0.75rem" }}>Calculando…</span>}
              {!metricsLoading && metricsError && (
                <span style={{ fontSize: "0.75rem", color: "var(--color-danger)" }}>Error métricas</span>
              )}
              {!metricsLoading && !metricsError && metrics && (
                <>
                  Eventos: {formatNumber(metrics.totalEvents)} • Conflictos: {formatNumber(metrics.conflictEvents)}
                </>
              )}
            </p>
            <p style={{ margin: 0, lineHeight: 1.4, fontSize: "0.75rem", opacity: 0.85 }}>
              <span style={{ color: 'var(--text-main)', fontWeight: 600, display: "block", marginBottom: "0.1rem" }}>Top ciudades (entryCity)</span>
              {citiesLoading && <span style={{ fontSize: "0.75rem" }}>Cargando…</span>}
              {!citiesLoading && citiesError && (
                <span style={{ fontSize: "0.75rem", color: "var(--color-danger)" }}>Error ciudades</span>
              )}
              {!citiesLoading && !citiesError && cities && cities.length === 0 && (
                <span style={{ fontSize: "0.75rem" }}>Sin datos aún.</span>
              )}
              {!citiesLoading && !citiesError && cities && cities.length > 0 && (
                <span style={{ fontSize: "0.75rem" }}>
                  {cities
                    .map((c) => `${c.entryCity} (${formatNumber(c.totalOperations)})`)
                    .join(" • ")}
                </span>
              )}
            </p>
          </div>
        </div>
      )}
    </section>
  );
}

export default function DashboardPage() {
  const [selectedFlightId, setSelectedFlightId] = useState(null);
  const flightsState = useDashboardFlights();
  const rawSummaryState = useDashboardSummary();

  const summaryState = { 
    loading: rawSummaryState.loading, 
    error: rawSummaryState.error, 
    summary: rawSummaryState.summary 
  }; 

  return (
    <main className="dashboard-page" style={{ padding: "1.5rem 2rem" }}>
      <div className="dashboard-container">
        <header className="dashboard-header" style={{ marginBottom: "1.5rem", paddingBottom: "1rem" }}>
          <h1 className="dashboard-title" style={{ fontSize: "2rem" }}> Dashboard Global</h1>
          <p className="dashboard-subtitle" style={{ fontSize: "0.95rem" }}>
            Monitoreo en tiempo real de Aerolíneas Rafael Pabón
          </p>
        </header>

        <SummarySection />

        <VisualAnalytics flightsState={flightsState} summaryState={summaryState} />

        <div className="dashboard-main-grid" style={{ gridTemplateColumns: "minmax(0, 1.8fr) minmax(0, 1fr)", gap: "1.5rem" }}>
          {/* Columna Izquierda - Tabla */}
          <FlightsTable
            flightsState={flightsState}
            onSelectFlight={setSelectedFlightId}
            selectedFlightId={selectedFlightId}
          />
          
          {/* Columna Derecha - Controles Pequeños Stackeados */}
          <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem", height: "100%" }}>
            <FlightDetailPanel flightId={selectedFlightId} />
            <TechnicalSection />
          </div>
        </div>
      </div>
    </main>
  );
}
