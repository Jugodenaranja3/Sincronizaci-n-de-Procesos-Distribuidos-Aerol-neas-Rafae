import { useState } from "react";
import { mockFlights, mockAirports } from "../api_state/mockData.js";
import SeatMap from "./SeatMap.jsx";

export default function FlightSearch() {
  const [activeTab, setActiveTab] = useState("Reserva");
  const [searchParams, setSearchParams] = useState({
    origin: "",
    destination: "",
    departureDate: "",
    returnDate: "",
    passengers: 1,
    class: "Económica"
  });
  const [results, setResults] = useState([]);
  const [searched, setSearched] = useState(false);
  const [selectedFlight, setSelectedFlight] = useState(null);

  const handleChange = (e) => {
    setSearchParams({ ...searchParams, [e.target.name]: e.target.value });
  };

  const handleSearch = () => {
    const filtered = mockFlights.filter(
      (flight) =>
        flight.origin.toLowerCase().includes(searchParams.origin.toLowerCase()) &&
        flight.destination.toLowerCase().includes(searchParams.destination.toLowerCase()) &&
        flight.class === searchParams.class
    );
    setResults(filtered);
    setSearched(true);
  };

  const handleSelectFlight = (flight) => {
    setSelectedFlight(flight);
  };

  const handleBackToSearch = () => {
    setSelectedFlight(null);
  };

  if (selectedFlight) {
    return <SeatMap flightId={selectedFlight.id} onBack={handleBackToSearch} />;
  }

  return (
    <div className="page-wrapper">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">AP</div>
          <div className="brand-text">
            <span>Aerolíneas</span>
            <strong>Pabón</strong>
          </div>
        </div>

        <nav className="topnav">
          <span className="locale-pill">ES</span>
          <span className="country-pill">BOLIVIA ▾</span>
          <a href="#">Viajes</a>
          <a href="#">Elévate</a>
          <a href="#">Centro de Ayuda</a>
        </nav>
      </header>

      <section className="search-card-wrapper">
        <div className="search-card">
          <div className="search-tabs">
            {["Reserva", "Cambia tu vuelo", "Iniciar Check-in", "Estado de vuelo"].map((tab) => (
              <button
                key={tab}
                type="button"
                className={`search-tab ${activeTab === tab ? "active" : ""}`}
                onClick={() => setActiveTab(tab)}
              >
                {tab}
              </button>
            ))}
          </div>

          <div className="search-grid">
            <div className="field-block">
              <label htmlFor="origin">Origen</label>
              <select
                id="origin"
                name="origin"
                value={searchParams.origin}
                onChange={handleChange}
                className="input-field"
              >
                <option value="">Selecciona origen</option>
                {mockAirports.map((airport) => (
                  <option key={airport.code} value={airport.fullName}>
                    {airport.fullName}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label htmlFor="destination">Destino</label>
              <select
                id="destination"
                name="destination"
                value={searchParams.destination}
                onChange={handleChange}
                className="input-field"
              >
                <option value="">Selecciona destino</option>
                {mockAirports.map((airport) => (
                  <option key={airport.code} value={airport.fullName}>
                    {airport.fullName}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label htmlFor="departureDate">Salida</label>
              <input
                id="departureDate"
                name="departureDate"
                type="date"
                value={searchParams.departureDate}
                onChange={handleChange}
                className="input-field"
              />
            </div>

            <div className="field-block">
              <label htmlFor="returnDate">Regreso</label>
              <input
                id="returnDate"
                name="returnDate"
                type="date"
                value={searchParams.returnDate}
                onChange={handleChange}
                className="input-field"
              />
            </div>
          </div>

          <div className="search-grid" style={{ marginTop: "1rem" }}>
            <div className="field-block">
              <label htmlFor="passengers">Pasajeros</label>
              <input
                id="passengers"
                name="passengers"
                type="number"
                min="1"
                value={searchParams.passengers}
                onChange={handleChange}
                className="input-field"
              />
            </div>
            <div className="field-block">
              <label htmlFor="class">Clase</label>
              <select
                id="class"
                name="class"
                value={searchParams.class}
                onChange={handleChange}
                className="input-field"
              >
                <option value="Económica">Económica</option>
                <option value="Primera Clase">Primera Clase</option>
              </select>
            </div>
          </div>

          <div className="cta-row">
            <div className="passenger-summary">
              {searchParams.class} | {searchParams.passengers} Adulto{searchParams.passengers > 1 ? "s" : ""}
            </div>
            <button type="button" className="button-primary" onClick={handleSearch}>
              Buscar vuelo
            </button>
          </div>
        </div>
      </section>

      {searched && (
        <section className="results-panel">
          {results.length === 0 ? (
            <div className="result-card">
              <p>No se encontraron vuelos para los criterios seleccionados.</p>
            </div>
          ) : (
            results.map((flight) => (
              <article key={flight.id} className="result-card">
                <div className="result-header">
                  <div>
                    <h3>{flight.flightNumber} • {flight.airline}</h3>
                    <div className="result-meta">
                      <span><strong>{flight.origin}</strong> → {flight.destination}</span>
                      <span>Salida {flight.departureTime} · Llegada {flight.arrivalTime}</span>
                    </div>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <p style={{ margin: 0, fontSize: "1.75rem", fontWeight: 700, color: "var(--primary)" }}>${flight.price.toLocaleString()}</p>
                    <small style={{ color: "var(--muted)" }}>{flight.duration}</small>
                  </div>
                </div>

                <div className="result-meta" style={{ marginTop: "1rem" }}>
                  <span>Clase: {flight.class}</span>
                  <span>Asientos disponibles: {flight.seatsAvailable}</span>
                </div>

                <div className="result-actions">
                  <button type="button" onClick={() => handleSelectFlight(flight)}>
                    Seleccionar
                  </button>
                </div>
              </article>
            ))
          )}
        </section>
      )}
    </div>
  );
}
