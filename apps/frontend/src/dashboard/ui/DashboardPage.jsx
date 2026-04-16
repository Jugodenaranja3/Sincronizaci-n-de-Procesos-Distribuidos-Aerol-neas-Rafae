import { useEffect, useMemo, useState } from "react";
import {
  useDashboardSummary,
  useDashboardFlights,
  useDashboardTickets,
  useDashboardMatrixRoutes,
  useDashboardInputsOverview,
  useFlightDetail,
  useTechnicalHealth,
  useEntryCityAnalytics,
  useSyncMetrics,
  useNodeHealth,
  useFlightStatusBreakdown,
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
import "./dashboard.css";

const COLORS = ["#0057a8", "#4aa7d8", "#f6b81a", "#16a34a", "#dc2626", "#0f766e", "#1e3a8a"];

const FLEET_MODEL_MAP = {
  "1": "Airbus A320neo",
  "2": "Boeing 737 MAX 8",
  "3": "Airbus A321neo",
  "4": "Boeing 787-9 Dreamliner",
  "5": "Airbus A330-900neo",
  "6": "Boeing 777-300ER",
  "7": "Airbus A350-900",
  "8": "Embraer E195-E2",
  "9": "Boeing 737-800",
  "10": "Airbus A319",
  "11": "Boeing 767-300ER",
  "12": "Airbus A330-200",
  "13": "Boeing 757-200",
  "14": "Airbus A321",
  "15": "Boeing 777-200LR",
  "16": "Airbus A350-1000",
  "17": "Boeing 787-8 Dreamliner",
  "18": "Airbus A220-300",
  "19": "Boeing 737-700",
  "20": "Airbus A320",
};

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

function resolveAircraftModelName(fleetId) {
  if (!fleetId) return "Sin modelo";
  return FLEET_MODEL_MAP[String(fleetId)] || `Modelo comercial (${fleetId})`;
}

function parseSeatNumber(seatNumber) {
  if (!seatNumber) return { row: Number.MAX_SAFE_INTEGER, letter: "" };
  const match = String(seatNumber).match(/^(\d+)([A-Z]+)$/i);
  if (!match) return { row: Number.MAX_SAFE_INTEGER, letter: String(seatNumber) };
  return { row: Number(match[1]), letter: match[2].toUpperCase() };
}

function seatSorter(a, b) {
  const pa = parseSeatNumber(a.seatNumber);
  const pb = parseSeatNumber(b.seatNumber);
  if (pa.row !== pb.row) return pa.row - pb.row;
  return pa.letter.localeCompare(pb.letter);
}

function SeatBox({ seat, clsName, isSelected, onClick }) {
  return (
    <button
      type="button"
      className={`seat-box ${seat.seatState}`}
      title={`${seat.seatNumber} - ${seat.seatClass} - ${seat.seatState}`}
      onClick={() => onClick(seat)}
      style={{
        outline: isSelected ? "2px solid var(--dashboard-color-primary)" : "none",
        transform: isSelected ? "scale(1.08)" : undefined,
      }}
    >
      <div className="seat-box-number">{seat.seatNumber}</div>
      <div className="seat-box-class">{clsName}</div>
    </button>
  );
}

function SeatMapAircraft({ seats, selectedSeatId, onSeatClick }) {
  if (!seats || seats.length === 0) {
    return <p style={{ fontSize: "0.75rem", color: "var(--dashboard-text-muted)", margin: 0 }}>No hay asientos.</p>;
  }

  const sorted = [...seats].sort(seatSorter);
  const firstClassAll = sorted.filter((s) => s.seatClass === "FIRST");
  const economyAll = sorted.filter((s) => s.seatClass === "ECONOMY");

  // Visual layout: 2-2 para First Class, 3-3 para Economy
  const firstClass = firstClassAll.slice(0, 12); // 3 filas de 4 = 12
  const economy = economyAll.slice(0, 48); // 8 filas de 6 = 48

  const firstClassRows = [];
  for (let i = 0; i < firstClass.length; i += 4) {
    firstClassRows.push(firstClass.slice(i, i + 4));
  }

  const economyRows = [];
  for (let i = 0; i < economy.length; i += 6) {
    economyRows.push(economy.slice(i, i + 6));
  }

  return (
    <div className="aircraft-map-shell">
      <div className="aircraft-map-nose" />
      <div className="aircraft-map-body">
        <div className="aircraft-cabin-section">
          <div className="aircraft-cabin-title">Primera Clase (12)</div>
          <div className="aircraft-seat-grid">
            {firstClassRows.map((row, rIdx) => (
              <div key={rIdx} className="aircraft-row">
                <div className="aircraft-seat-block block-2">
                  {row.slice(0, 2).map((seat) => (
                    <SeatBox
                      key={seat.id}
                      seat={seat}
                      clsName="1ST"
                      isSelected={selectedSeatId === seat.id}
                      onClick={onSeatClick}
                    />
                  ))}
                </div>
                <div className="aircraft-aisle" />
                <div className="aircraft-seat-block block-2">
                  {row.slice(2, 4).map((seat) => (
                    <SeatBox
                      key={seat.id}
                      seat={seat}
                      clsName="1ST"
                      isSelected={selectedSeatId === seat.id}
                      onClick={onSeatClick}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="aircraft-cabin-divider" />

        <div className="aircraft-cabin-section">
          <div className="aircraft-cabin-title">Economy (48)</div>
          <div className="aircraft-seat-grid">
            {economyRows.map((row, rIdx) => (
              <div key={rIdx} className="aircraft-row">
                <div className="aircraft-seat-block block-3">
                  {row.slice(0, 3).map((seat) => (
                    <SeatBox
                      key={seat.id}
                      seat={seat}
                      clsName="ECO"
                      isSelected={selectedSeatId === seat.id}
                      onClick={onSeatClick}
                    />
                  ))}
                </div>
                <div className="aircraft-aisle" />
                <div className="aircraft-seat-block block-3">
                  {row.slice(3, 6).map((seat) => (
                    <SeatBox
                      key={seat.id}
                      seat={seat}
                      clsName="ECO"
                      isSelected={selectedSeatId === seat.id}
                      onClick={onSeatClick}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="aircraft-map-tail" />
    </div>
  );
}

function SeatOwnerInspector({ selectedSeat, assignment }) {
  if (!selectedSeat) {
    return (
      <div className="detail-panel-section" style={{ padding: "0.85rem 1rem" }}>
        <h3 style={{ fontSize: "0.9rem", marginBottom: "0.5rem" }}>Detalle de Asiento</h3>
        <p style={{ margin: 0, fontSize: "0.78rem", color: "var(--dashboard-text-muted)" }}>
          Haz click en un asiento para ver si esta reservado/comprado y por quien.
        </p>
      </div>
    );
  }

  return (
    <div className="detail-panel-section" style={{ padding: "0.85rem 1rem" }}>
      <h3 style={{ fontSize: "0.9rem", marginBottom: "0.5rem" }}>Detalle de Asiento</h3>
      <p style={{ margin: "0 0 0.4rem 0", fontSize: "0.8rem" }}>
        <strong>{selectedSeat.seatNumber}</strong> | {selectedSeat.seatClass} | {selectedSeat.seatState}
      </p>
      {!assignment && (
        <p style={{ margin: 0, fontSize: "0.76rem", color: "var(--dashboard-text-muted)" }}>
          No hay reserva/compra asociada para este asiento en este momento.
        </p>
      )}
      {assignment && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "0.4rem", fontSize: "0.76rem" }}>
          <div><strong>Tipo:</strong> {assignment.assignmentType}</div>
          <div><strong>Estado:</strong> {assignment.assignmentStatus}</div>
          <div><strong>Pasaporte:</strong> {assignment.passportNumber || "-"}</div>
          <div><strong>Pasajero:</strong> {assignment.fullName || "-"}</div>
          <div><strong>Email:</strong> {assignment.email || "-"}</div>
          <div><strong>Ticket:</strong> {assignment.ticketNumber || "-"}</div>
        </div>
      )}
    </div>
  );
}

function KpiCard({ label, value, accent }) {
  let cardClass = "kpi-card kpi-card-navy";
  if (accent === "#15803d") cardClass = "kpi-card kpi-card-success";
  else if (accent === "#a16207") cardClass = "kpi-card kpi-card-gold";
  else if (accent === "#0369a1") cardClass = "kpi-card kpi-card-blue";
  else if (accent === "#b45309") cardClass = "kpi-card kpi-card-danger";
  else if (accent === "#0f766e") cardClass = "kpi-card kpi-card-blue";

  return (
    <div className={cardClass}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
    </div>
  );
}

function SummarySection() {
  const { loading, error, summary } = useDashboardSummary();

  return (
    <section style={{ marginBottom: "1.5rem" }}>
      <h2 className="dashboard-section-title" style={{ marginBottom: "0.75rem" }}>Resumen Operativo</h2>
      {loading && <p>Cargando resumen...</p>}
      {error && !loading && <p style={{ color: "var(--dashboard-color-danger)" }}>Error al cargar resumen: {error}</p>}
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
  const { items: statusItems } = useFlightStatusBreakdown();

  const statusData = useMemo(() => {
    if (statusItems && statusItems.length > 0) {
      return statusItems.map((item) => ({ name: item.status, value: item.total }));
    }
    if (!flights || flights.length === 0) return [];
    const counts = flights.reduce((acc, flight) => {
      const status = flight.status || "UNKNOWN";
      acc[status] = (acc[status] || 0) + 1;
      return acc;
    }, {});
    return Object.keys(counts).map((key) => ({ name: key, value: counts[key] }));
  }, [statusItems, flights]);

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
      <h2 className="dashboard-section-title" style={{ marginBottom: "0.75rem" }}>Analiticas Globales</h2>

      <div className="dashboard-charts-grid">
        <div className="dashboard-card" style={{ padding: "1.25rem" }}>
          <h3 className="dashboard-chart-title">Distribucion de Estados de Vuelo</h3>
          <div className="dashboard-chart-box">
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
                    <Cell key={`cell-${entry.name}-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <RechartsTooltip contentStyle={{ backgroundColor: "rgba(15, 23, 42, 0.9)", border: "1px solid var(--dashboard-border-subtle)", borderRadius: "8px", color: "#fff", padding: "8px" }} />
                <Legend verticalAlign="bottom" height={24} wrapperStyle={{ fontSize: "0.75rem", color: "var(--dashboard-text-muted)", paddingTop: "10px" }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="dashboard-card" style={{ padding: "1.25rem" }}>
          <h3 className="dashboard-chart-title">Ocupacion de Asientos Global</h3>
          <div className="dashboard-chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={seatsData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" vertical={false} />
                <XAxis dataKey="name" stroke="var(--dashboard-text-muted)" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="var(--dashboard-text-muted)" fontSize={11} tickLine={false} axisLine={false} />
                <RechartsTooltip cursor={{ fill: "rgba(255,255,255,0.05)" }} contentStyle={{ backgroundColor: "rgba(15, 23, 42, 0.9)", border: "1px solid var(--dashboard-border-subtle)", borderRadius: "8px", color: "#fff", padding: "8px" }} />
                <Bar dataKey="Asientos" radius={[4, 4, 0, 0]} maxBarSize={40}>
                  {seatsData.map((entry, index) => (
                    <Cell key={`bar-${entry.name}-${index}`} fill={entry.fill} />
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
  const {
    loading,
    error,
    flights,
    meta,
    page,
    pageSize,
    setPage,
    onlyWithSeats,
    setOnlyWithSeats,
  } = flightsState;

  const [searchTerm, setSearchTerm] = useState("");

  const filteredFlights = useMemo(() => {
    if (!flights) return [];
    if (!searchTerm) return flights;
    const lowerSearch = searchTerm.toLowerCase();
    return flights.filter(f => 
      String(f.flightCode || "").toLowerCase().includes(lowerSearch) ||
      String(f.originAirportCode || "").toLowerCase().includes(lowerSearch) ||
      String(f.destinationAirportCode || "").toLowerCase().includes(lowerSearch)
    );
  }, [flights, searchTerm]);

  const totalItems = meta?.total || 0;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const startIndex = totalItems === 0 ? 0 : (page - 1) * pageSize;

  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "0.75rem", gap: "1rem", flexWrap: "wrap" }}>
        <h2 className="dashboard-section-title" style={{ margin: "0" }}>Panel de Vuelos</h2>
        <div style={{ display: "flex", alignItems: "center", gap: "0.8rem", flexWrap: "wrap" }}>
          <input
            type="text"
            placeholder="Buscar vuelo o ruta..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{
              background: "var(--bg-card)",
              border: "1px solid var(--border-color)",
              color: "var(--text-main)",
              padding: "0.4rem 0.8rem",
              borderRadius: "20px",
              fontSize: "0.8rem",
              outline: "none"
            }}
          />
          <label style={{ fontSize: "0.8rem", color: "var(--dashboard-text-muted)", display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
            <input
              type="checkbox"
              checked={onlyWithSeats}
              onChange={(e) => setOnlyWithSeats(e.target.checked)}
            />
            Solo vuelos con asientos
          </label>
          <span style={{ fontSize: "0.8rem", color: "var(--dashboard-color-primary)", fontWeight: 600 }}>
            Total: {totalItems} | Pagina: {page}/{totalPages}
          </span>
        </div>
      </div>

      {loading && <p>Cargando vuelos...</p>}
      {error && !loading && <p style={{ color: "var(--dashboard-color-danger)" }}>Error al cargar vuelos: {error}</p>}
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
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Modelo avion</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>Eco (D/R/V)</th>
                <th style={{ padding: "0.8rem 1rem", textAlign: "left" }}>First (D/R/V)</th>
              </tr>
            </thead>
            <tbody>
              {filteredFlights.map((flight) => {
                const isSelected = selectedFlightId === flight.id;
                return (
                  <tr key={flight.id} onClick={() => onSelectFlight(flight.id)} className={isSelected ? "selected" : ""} style={{ cursor: "pointer" }}>
                    <td style={{ padding: "0.8rem 1rem", fontWeight: 600, color: "var(--dashboard-color-primary)" }}>{flight.flightCode}</td>
                    <td style={{ padding: "0.8rem 1rem" }}>{flight.originAirportCode} <span style={{ opacity: 0.5 }}>-&gt;</span> {flight.destinationAirportCode}</td>
                    <td style={{ padding: "0.8rem 1rem", color: "var(--dashboard-text-muted)", fontSize: "0.75rem" }}>{formatDateTime(flight.scheduledDepartureUtcMs)}</td>
                    <td style={{ padding: "0.8rem 1rem" }}>
                      <span style={{
                        padding: "0.2rem 0.4rem", borderRadius: "4px", fontSize: "0.7rem", fontWeight: "600",
                        background: flight.status === "SCHEDULED" ? "rgba(56, 189, 248, 0.15)" : "rgba(255,255,255,0.1)",
                        color: flight.status === "SCHEDULED" ? "var(--dashboard-color-info)" : "inherit"
                      }}>
                        {flight.status}
                      </span>
                    </td>
                    <td style={{ padding: "0.8rem 1rem", color: "var(--dashboard-text-muted)", fontSize: "0.78rem" }}>
                      {resolveAircraftModelName(flight.aircraftFleetId)}
                    </td>
                    <td style={{ padding: "0.8rem 1rem", fontSize: "0.8rem", fontWeight: 500 }}>
                      <span style={{ color: "var(--dashboard-color-success)" }}>{formatNumber(flight.economySeatsAvailable)}</span> / <span style={{ color: "var(--dashboard-color-warning)" }}>{formatNumber(flight.economySeatsReserved)}</span> / <span style={{ color: "var(--dashboard-color-danger)" }}>{formatNumber(flight.economySeatsSold)}</span>
                    </td>
                    <td style={{ padding: "0.8rem 1rem", fontSize: "0.8rem", fontWeight: 500 }}>
                      <span style={{ color: "var(--dashboard-color-success)" }}>{formatNumber(flight.firstClassSeatsAvailable)}</span> / <span style={{ color: "var(--dashboard-color-warning)" }}>{formatNumber(flight.firstClassSeatsReserved)}</span> / <span style={{ color: "var(--dashboard-color-danger)" }}>{formatNumber(flight.firstClassSeatsSold)}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.8rem 1rem", marginTop: "auto", borderTop: "1px solid var(--dashboard-border-subtle)" }}>
            <span style={{ fontSize: "0.8rem", color: "var(--dashboard-text-muted)" }}>
              Viendo {totalItems === 0 ? 0 : startIndex + 1}-{Math.min(startIndex + filteredFlights.length, totalItems)}
            </span>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button
                onClick={() => setPage(Math.max(1, page - 1))}
                disabled={page === 1}
                style={{
                  background: page === 1 ? "rgba(255,255,255,0.05)" : "rgba(56, 189, 248, 0.15)",
                  color: page === 1 ? "var(--dashboard-text-muted)" : "var(--dashboard-color-primary)",
                  border: "1px solid var(--dashboard-border-subtle)",
                  padding: "0.3rem 0.6rem", borderRadius: "4px", cursor: page === 1 ? "not-allowed" : "pointer",
                  transition: "var(--dashboard-transition)", fontSize: "0.8rem", fontWeight: 600
                }}
              >
                Anterior
              </button>
              <button
                onClick={() => setPage(Math.min(totalPages, page + 1))}
                disabled={page === totalPages}
                style={{
                  background: page === totalPages ? "rgba(255,255,255,0.05)" : "rgba(56, 189, 248, 0.15)",
                  color: page === totalPages ? "var(--dashboard-text-muted)" : "var(--dashboard-color-primary)",
                  border: "1px solid var(--dashboard-border-subtle)",
                  padding: "0.3rem 0.6rem", borderRadius: "4px", cursor: page === totalPages ? "not-allowed" : "pointer",
                  transition: "var(--dashboard-transition)", fontSize: "0.8rem", fontWeight: 600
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

function TicketsPanel() {
  const ticketsState = useDashboardTickets();
  const { loading, error, items, meta, page, pageSize, status, setPage, setStatus } = ticketsState;
  const totalItems = meta?.total || 0;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));

  return (
    <section>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem", gap: "1rem", flexWrap: "wrap" }}>
        <h2 className="dashboard-section-title" style={{ margin: 0 }}>Tickets Comprados</h2>
        <label style={{ fontSize: "0.82rem" }}>
          Estado:&nbsp;
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="dashboard-select">
            <option value="">TODOS</option>
            <option value="PAID">PAID</option>
            <option value="REFUND_PENDING">REFUND_PENDING</option>
            <option value="REFUNDED">REFUNDED</option>
          </select>
        </label>
      </div>

      <div className="dashboard-card dashboard-table-wrapper" style={{ padding: 0 }}>
        {loading && <p style={{ padding: "1rem", margin: 0 }}>Cargando tickets...</p>}
        {error && !loading && <p style={{ padding: "1rem", margin: 0, color: "var(--dashboard-color-danger)" }}>Error: {error}</p>}
        {!loading && !error && items.length === 0 && <p style={{ padding: "1rem", margin: 0 }}>No hay tickets para mostrar.</p>}
        {!loading && !error && items.length > 0 && (
          <>
            <table className="dashboard-table" style={{ fontSize: "0.8rem" }}>
              <thead>
                <tr>
                  <th>Ticket</th>
                  <th>Estado</th>
                  <th>Vuelo</th>
                  <th>Asiento</th>
                  <th>Pasaporte</th>
                  <th>Pasajero</th>
                  <th>Precio</th>
                  <th>Emitido</th>
                </tr>
              </thead>
              <tbody>
                {items.map((ticket) => (
                  <tr key={ticket.ticketId}>
                    <td>{ticket.ticketNumber}</td>
                    <td>{ticket.ticketStatus}</td>
                    <td>{ticket.flightCode || "-"}</td>
                    <td>{ticket.seatNumber ? `${ticket.seatNumber} (${ticket.seatClass || "-"})` : "-"}</td>
                    <td>{ticket.passportNumber || "-"}</td>
                    <td>{ticket.fullName || "-"}</td>
                    <td>{formatNumber(ticket.pricePaid)}</td>
                    <td>{formatDateTime(ticket.issuedAtUtcMs)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.8rem 1rem", borderTop: "1px solid var(--dashboard-border-subtle)" }}>
              <span style={{ fontSize: "0.8rem", color: "var(--dashboard-text-muted)" }}>Total: {totalItems} | Pagina: {page}/{totalPages}</span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button className="dashboard-mini-btn" disabled={page <= 1} onClick={() => setPage(Math.max(1, page - 1))}>Anterior</button>
                <button className="dashboard-mini-btn" disabled={page >= totalPages} onClick={() => setPage(Math.min(totalPages, page + 1))}>Siguiente</button>
              </div>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

function MatrixRoutesPanel() {
  const matrixState = useDashboardMatrixRoutes();
  const { loading, error, items, meta, page, pageSize, setPage } = matrixState;
  const totalItems = meta?.total || 0;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));

  return (
    <section>
      <h2 className="dashboard-section-title" style={{ marginBottom: "0.75rem" }}>Matrices Costo/Tiempo</h2>
      <div className="dashboard-card dashboard-table-wrapper" style={{ padding: 0 }}>
        {loading && <p style={{ padding: "1rem", margin: 0 }}>Cargando matrices...</p>}
        {error && !loading && <p style={{ padding: "1rem", margin: 0, color: "var(--dashboard-color-danger)" }}>Error: {error}</p>}
        {!loading && !error && items.length === 0 && <p style={{ padding: "1rem", margin: 0 }}>No hay rutas en matrices.</p>}
        {!loading && !error && items.length > 0 && (
          <>
            <table className="dashboard-table" style={{ fontSize: "0.8rem" }}>
              <thead>
                <tr>
                  <th>Origen</th>
                  <th>Destino</th>
                  <th>Costo Economy</th>
                  <th>Costo First</th>
                  <th>Tiempo (min)</th>
                </tr>
              </thead>
              <tbody>
                {items.map((row) => (
                  <tr key={`${row.originAirportCode}-${row.destinationAirportCode}`}>
                    <td>{row.originAirportCode}</td>
                    <td>{row.destinationAirportCode}</td>
                    <td>{formatNumber(row.economyBaseCost)}</td>
                    <td>{formatNumber(row.firstClassBaseCost)}</td>
                    <td>{formatNumber(row.durationMinutes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.8rem 1rem", borderTop: "1px solid var(--dashboard-border-subtle)" }}>
              <span style={{ fontSize: "0.8rem", color: "var(--dashboard-text-muted)" }}>Total pares: {totalItems} | Pagina: {page}/{totalPages}</span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button className="dashboard-mini-btn" disabled={page <= 1} onClick={() => setPage(Math.max(1, page - 1))}>Anterior</button>
                <button className="dashboard-mini-btn" disabled={page >= totalPages} onClick={() => setPage(Math.min(totalPages, page + 1))}>Siguiente</button>
              </div>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

function InputsOverviewPanel() {
  const { loading, error, overview } = useDashboardInputsOverview();

  return (
    <section>
      <h2 className="dashboard-section-title" style={{ marginBottom: "0.75rem" }}>Inputs Cargados</h2>
      <div className="dashboard-card">
        {loading && <p style={{ margin: 0 }}>Cargando resumen de inputs...</p>}
        {error && !loading && <p style={{ margin: 0, color: "var(--dashboard-color-danger)" }}>Error: {error}</p>}
        {!loading && !error && overview && (
          <div className="dashboard-input-grid">
            <div><strong>Vuelos:</strong> {formatNumber(overview.totalFlights)}</div>
            <div><strong>Asientos:</strong> {formatNumber(overview.totalSeats)}</div>
            <div><strong>Pasajeros:</strong> {formatNumber(overview.totalPassengers)}</div>
            <div><strong>Reservas:</strong> {formatNumber(overview.totalReservations)}</div>
            <div><strong>Tickets:</strong> {formatNumber(overview.totalTickets)}</div>
            <div><strong>Route Edges:</strong> {formatNumber(overview.totalRouteEdges)}</div>
            <div><strong>Pares matriz economy:</strong> {formatNumber(overview.totalEconomyMatrixPairs)}</div>
            <div><strong>Pares matriz first:</strong> {formatNumber(overview.totalFirstClassMatrixPairs)}</div>
            <div><strong>Pares matriz tiempo:</strong> {formatNumber(overview.totalTimeMatrixPairs)}</div>
          </div>
        )}
      </div>
    </section>
  );
}

function FlightDetailPanel({ flightId }) {
  const { loading, error, detail, seats, seatAssignments } = useFlightDetail(flightId);
  const [selectedSeatId, setSelectedSeatId] = useState(null);

  useEffect(() => {
    setSelectedSeatId(null);
  }, [flightId]);

  const seatById = useMemo(() => {
    if (!seats) return {};
    return seats.reduce((acc, seat) => {
      acc[seat.id] = seat;
      return acc;
    }, {});
  }, [seats]);

  const assignmentBySeatId = useMemo(() => {
    if (!seatAssignments) return {};
    return seatAssignments.reduce((acc, item) => {
      acc[item.seatId] = item;
      return acc;
    }, {});
  }, [seatAssignments]);

  const selectedSeat = selectedSeatId ? seatById[selectedSeatId] : null;
  const selectedAssignment = selectedSeatId ? assignmentBySeatId[selectedSeatId] : null;

  if (!flightId) {
    return (
      <div className="dashboard-card dashboard-empty-detail">
        <p>Selecciona un vuelo</p>
      </div>
    );
  }

  return (
    <div className="dashboard-card" style={{ display: "flex", flexDirection: "column", flexGrow: 1 }}>
      <h2 style={{ fontSize: "1.1rem", fontWeight: 600, margin: "0 0 1rem 0", color: "#fff" }}>Ingreso</h2>

      {loading && <p style={{ fontSize: "0.85rem" }}>Cargando detalle...</p>}
      {error && !loading && <p style={{ color: "var(--dashboard-color-danger)", fontSize: "0.85rem" }}>Error: {error}</p>}
      {!loading && !error && detail && (
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div className="detail-panel-section" style={{ padding: "0.85rem 1rem" }}>
            <h3 style={{ fontSize: "0.9rem", marginBottom: "0.5rem" }}>Informacion Central</h3>
            <dl className="detail-dl" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.4rem", margin: 0 }}>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Vuelo</dt>
                <dd style={{ color: "var(--dashboard-color-primary)", fontSize: "0.95rem", margin: 0 }}>{detail.flightCode}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Ruta</dt>
                <dd style={{ fontSize: "0.95rem", margin: 0 }}>{detail.originAirportCode} <span style={{ opacity: 0.5 }}>-&gt;</span> {detail.destinationAirportCode}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Salida</dt>
                <dd style={{ margin: 0, fontSize: "0.85rem" }}>{formatDateTime(detail.scheduledDepartureUtcMs)}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Estado</dt>
                <dd style={{ margin: 0, fontSize: "0.85rem" }}>{detail.status}</dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Modelo avion</dt>
                <dd style={{ margin: 0, fontSize: "0.85rem" }}>
                  {resolveAircraftModelName(detail.aircraftFleetId)}
                </dd>
              </div>
              <div>
                <dt style={{ fontSize: "0.75rem" }}>Fleet ID</dt>
                <dd style={{ margin: 0, fontSize: "0.85rem" }}>{detail.aircraftFleetId || "-"}</dd>
              </div>
            </dl>
          </div>

          <div className="detail-panel-section" style={{ padding: "0.85rem 1rem" }}>
            <h3 style={{ display: "flex", alignItems: "baseline", gap: "0.5rem", fontSize: "0.9rem", marginBottom: "0.5rem" }}>
              Mapa Asientos <span style={{ fontSize: "0.65rem", fontWeight: "normal", color: "var(--dashboard-text-muted)" }}>(vista avion)</span>
            </h3>
            {!seats && <p style={{ fontSize: "0.75rem", color: "var(--dashboard-text-muted)", margin: 0 }}>Cargando...</p>}
            {seats && seats.length === 0 && (
              <p style={{ fontSize: "0.75rem", color: "var(--dashboard-text-muted)", margin: 0 }}>
                Este vuelo no tiene asientos sembrados todavia. Puedes activar "Solo vuelos con asientos" para ver solo vuelos con cabina disponible.
              </p>
            )}
            {seats && seats.length > 0 && (
              <>
                <SeatMapAircraft
                  seats={seats}
                  selectedSeatId={selectedSeatId}
                  onSeatClick={(seat) => setSelectedSeatId(seat.id)}
                />
                <div style={{ marginTop: "0.75rem" }}>
                  <SeatOwnerInspector selectedSeat={selectedSeat} assignment={selectedAssignment} />
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function FlightDetailModal({ flightId, onClose }) {
  if (!flightId) return null;

  return (
    <div className="dashboard-modal-backdrop" onClick={onClose} role="presentation">
      <div className="dashboard-modal" onClick={(e) => e.stopPropagation()}>
        <div className="dashboard-modal-header">
          <h2>Detalle de vuelo</h2>
          <button type="button" className="dashboard-modal-close" onClick={onClose}>
            Cerrar
          </button>
        </div>
        <FlightDetailPanel flightId={flightId} />
      </div>
    </div>
  );
}

function TechnicalSection() {
  const { loading, error, health } = useTechnicalHealth();
  const { loading: metricsLoading, error: metricsError, metrics } = useSyncMetrics();
  const { loading: citiesLoading, error: citiesError, items: cities } = useEntryCityAnalytics(5);
  const { loading: nodesLoading, error: nodesError, nodes } = useNodeHealth();

  return (
    <section className="dashboard-technical-card" style={{ padding: "1.25rem", borderStyle: "solid" }}>
      <h2 className="dashboard-technical-title" style={{ fontSize: "1.05rem", marginBottom: "0.75rem" }}>Salud Tecnica</h2>
      {loading && <p style={{ fontSize: "0.8rem", margin: 0 }}>Consultando...</p>}
      {error && !loading && <p style={{ color: "var(--dashboard-color-danger)", fontSize: "0.8rem", margin: 0 }}>Error: {error}</p>}
      {!loading && !error && health && (
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1.1fr) minmax(0,1.1fr)", gap: "0.75rem" }}>
          <div>
            <p style={{ margin: "0 0 0.5rem 0", lineHeight: 1.4, fontSize: "0.8rem" }}>
              <span style={{ color: "var(--dashboard-text-main)", fontWeight: 600, display: "block" }}>Bases de Datos</span>
              PG: <span style={{ color: health.postgres ? "var(--dashboard-color-success)" : "var(--dashboard-color-danger)" }}>{health.postgres ? "OK" : "CAIDO"}</span><br />
              MDB: <span style={{ color: health.mongo ? "var(--dashboard-color-success)" : "var(--dashboard-color-danger)" }}>{health.mongo ? "OK" : "CAIDO"}</span>
            </p>
            <p style={{ margin: "0 0 0.5rem 0", lineHeight: 1.4, fontSize: "0.75rem" }}>
              <span style={{ color: "var(--dashboard-text-main)", fontWeight: 600, display: "block" }}>Nodos Docker</span>
              {nodesLoading && <span>Cargando estado nodos...</span>}
              {!nodesLoading && nodesError && <span style={{ color: "var(--dashboard-color-danger)" }}>Error nodos</span>}
              {!nodesLoading && !nodesError && nodes.length > 0 && (
                <span>
                  {nodes
                    .map((node) => `${node.nodeId}: ${node.healthy ? "OK" : "DOWN"}`)
                    .join(" | ")}
                </span>
              )}
            </p>
            <p style={{ margin: 0, lineHeight: 1.4, fontSize: "0.75rem", opacity: 0.8 }}>
              Timeout: 10s | Refund: 15m
            </p>
          </div>
          <div>
            <p style={{ margin: "0 0 0.35rem 0", lineHeight: 1.4, fontSize: "0.8rem" }}>
              <span style={{ color: "var(--dashboard-text-main)", fontWeight: 600, display: "block" }}>Sync local</span>
              {metricsLoading && <span style={{ fontSize: "0.75rem" }}>Calculando...</span>}
              {!metricsLoading && metricsError && <span style={{ fontSize: "0.75rem", color: "var(--dashboard-color-danger)" }}>Error metricas</span>}
              {!metricsLoading && !metricsError && metrics && (
                <>
                  Eventos: {formatNumber(metrics.totalEvents)} | Conflictos: {formatNumber(metrics.conflictEvents)} | Pendientes: {formatNumber(metrics.pendingReplicaLogs)}
                </>
              )}
            </p>
            <p style={{ margin: 0, lineHeight: 1.4, fontSize: "0.75rem", opacity: 0.85 }}>
              <span style={{ color: "var(--dashboard-text-main)", fontWeight: 600, display: "block", marginBottom: "0.1rem" }}>Top ciudades (entryCity)</span>
              {citiesLoading && <span style={{ fontSize: "0.75rem" }}>Cargando...</span>}
              {!citiesLoading && citiesError && <span style={{ fontSize: "0.75rem", color: "var(--dashboard-color-danger)" }}>Error ciudades</span>}
              {!citiesLoading && !citiesError && cities && cities.length === 0 && <span style={{ fontSize: "0.75rem" }}>Sin datos aun.</span>}
              {!citiesLoading && !citiesError && cities && cities.length > 0 && (
                <span style={{ fontSize: "0.75rem" }}>
                  {cities.map((city) => `${city.entryCity} (${formatNumber(city.totalOperations)})`).join(" | ")}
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
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [category, setCategory] = useState("RESUMEN_GENERAL");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const flightsState = useDashboardFlights();
  const rawSummaryState = useDashboardSummary();

  const summaryState = {
    loading: rawSummaryState.loading,
    error: rawSummaryState.error,
    summary: rawSummaryState.summary,
  };

  const handleSelectFlight = (flightId) => {
    setSelectedFlightId(flightId);
    setIsModalOpen(true);
  };

  const CATEGORY_OPTIONS = [
    { value: "RESUMEN_GENERAL", label: "Resumen General", icon: "📊" },
    { value: "VUELOS_Y_ASIENTOS", label: "Vuelos y Asientos", icon: "✈️" },
    { value: "TICKETS_COMPRADOS", label: "Tickets Comprados", icon: "🎫" },
    { value: "MATRICES_COSTO_TIEMPO", label: "Matrices Costo/Tiempo", icon: "📈" },
    { value: "INPUTS_CARGADOS", label: "Inputs Cargados", icon: "📥" },
    { value: "SALUD_TECNICA", label: "Salud Tecnica", icon: "⚙️" },
  ];

  const renderCategoryPanel = () => {
    if (category === "RESUMEN_GENERAL") {
      return (
        <>
          <SummarySection />
          <VisualAnalytics flightsState={flightsState} summaryState={summaryState} />
        </>
      );
    }

    if (category === "VUELOS_Y_ASIENTOS") {
      return (
        <FlightsTable
          flightsState={flightsState}
          onSelectFlight={handleSelectFlight}
          selectedFlightId={selectedFlightId}
        />
      );
    }

    if (category === "TICKETS_COMPRADOS") {
      return <TicketsPanel />;
    }

    if (category === "MATRICES_COSTO_TIEMPO") {
      return <MatrixRoutesPanel />;
    }

    if (category === "INPUTS_CARGADOS") {
      return <InputsOverviewPanel />;
    }

    return <TechnicalSection />;
  };

  return (
    <div className="dashboard-layout">
      <aside className={`dashboard-sidebar ${!isSidebarOpen ? "closed" : ""}`}>
        <div className="sidebar-header">
          <div className="sidebar-logo">ARP</div>
          <div className="sidebar-logo-text">Admin Panel</div>
        </div>
        <div className="sidebar-content">
          <div className="sidebar-category-title">Main Menu</div>
          <nav className="sidebar-nav">
            {CATEGORY_OPTIONS.map((option) => (
              <button
                key={option.value}
                className={`sidebar-nav-item ${category === option.value ? "active" : ""}`}
                onClick={() => setCategory(option.value)}
              >
                <span className="sidebar-nav-icon">{option.icon}</span>
                <span className="sidebar-nav-label">{option.label}</span>
              </button>
            ))}
          </nav>
        </div>
      </aside>

      <main className="dashboard-main">
        <header className="dashboard-topbar">
          <div className="topbar-left">
            <button className="sidebar-toggle-btn" onClick={() => setIsSidebarOpen(!isSidebarOpen)}>
              <svg width="24" height="24" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16"></path></svg>
            </button>
            <div className="topbar-search">
              <svg width="16" height="16" fill="none" stroke="var(--text-muted)" strokeWidth="2" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-4.35-4.35M17 10.5A6.5 6.5 0 114 10.5a6.5 6.5 0 0113 0z"></path></svg>
              <input type="text" placeholder="Search..." />
            </div>
          </div>
          <div className="topbar-right">
            <div className="profile-pill">
              <div className="profile-avatar">S</div>
              <span>System</span>
            </div>
          </div>
        </header>

        <div className="dashboard-content-area">
          <header className="dashboard-page-header">
            <h1 className="dashboard-title">Dashboard Global</h1>
            <p className="dashboard-subtitle">Monitoreo en tiempo real de Aerolíneas Rafael Pabón</p>
          </header>

          <div className="dashboard-panels-container">
            {renderCategoryPanel()}
          </div>
        </div>

        {isModalOpen && (
          <FlightDetailModal
            flightId={selectedFlightId}
            onClose={() => setIsModalOpen(false)}
          />
        )}
      </main>
    </div>
  );
}
