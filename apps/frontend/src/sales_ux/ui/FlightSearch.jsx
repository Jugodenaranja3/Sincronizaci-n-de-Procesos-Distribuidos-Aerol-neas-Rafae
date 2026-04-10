import { useState } from "react";
import { mockFlights, mockAirports } from "../api_state/mockData.js";
import SeatMap from "./SeatMap.jsx";

export default function FlightSearch() {
  const [searchParams, setSearchParams] = useState({
    origin: "",
    destination: "",
    departureDate: "",
    returnDate: "",
    passengers: 1,
    class: "Economy"
  });
  const [results, setResults] = useState([]);
  const [searched, setSearched] = useState(false);
  const [selectedFlight, setSelectedFlight] = useState(null);

  const handleChange = (e) => {
    setSearchParams({ ...searchParams, [e.target.name]: e.target.value });
  };

  const handleSearch = () => {
    // Simulate search: filter flights based on origin and destination
    const filtered = mockFlights.filter(
      (flight) =>
        flight.origin.includes(searchParams.origin) &&
        flight.destination.includes(searchParams.destination)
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
    <div style={{ fontFamily: "Arial, sans-serif", backgroundColor: "#f5f5f5", minHeight: "100vh" }}>
      {/* Header inspired by Emirates */}
      <header style={{ backgroundColor: "#003366", color: "white", padding: "1rem", textAlign: "center" }}>
        <h1>Aerolíneas Rafael Pabón - Reserva de Vuelos</h1>
      </header>

      <div style={{ maxWidth: "1200px", margin: "0 auto", padding: "2rem" }}>
        {/* Search Form */}
        <div style={{ backgroundColor: "white", padding: "2rem", borderRadius: "8px", boxShadow: "0 2px 10px rgba(0,0,0,0.1)", marginBottom: "2rem" }}>
          <h2>Buscar Vuelos</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem" }}>
            <select name="origin" value={searchParams.origin} onChange={handleChange} style={inputStyle}>
              <option value="">Origen</option>
              {mockAirports.map(airport => (
                <option key={airport.code} value={airport.fullName}>{airport.fullName}</option>
              ))}
            </select>
            <select name="destination" value={searchParams.destination} onChange={handleChange} style={inputStyle}>
              <option value="">Destino</option>
              {mockAirports.map(airport => (
                <option key={airport.code} value={airport.fullName}>{airport.fullName}</option>
              ))}
            </select>
            <input type="date" name="departureDate" value={searchParams.departureDate} onChange={handleChange} style={inputStyle} />
            <input type="date" name="returnDate" value={searchParams.returnDate} onChange={handleChange} style={inputStyle} />
            <input type="number" name="passengers" value={searchParams.passengers} onChange={handleChange} min="1" style={inputStyle} placeholder="Pasajeros" />
            <select name="class" value={searchParams.class} onChange={handleChange} style={inputStyle}>
              <option value="Economy">Económica</option>
              <option value="Business">Business</option>
              <option value="First">Primera Clase</option>
            </select>
          </div>
          <button onClick={handleSearch} style={{ ...buttonStyle, marginTop: "1rem" }}>Buscar Vuelos</button>
        </div>

        {/* Results */}
        {searched && (
          <div>
            <h2>Resultados de Vuelos</h2>
            {results.length === 0 ? (
              <p>No se encontraron vuelos para los criterios seleccionados.</p>
            ) : (
              <div style={{ display: "grid", gap: "1rem" }}>
                {results.map(flight => (
                  <div key={flight.id} style={{ backgroundColor: "white", padding: "1rem", borderRadius: "8px", boxShadow: "0 1px 5px rgba(0,0,0,0.1)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div>
                        <h3>{flight.flightNumber} - {flight.airline}</h3>
                        <p>{flight.origin} → {flight.destination}</p>
                        <p>Salida: {flight.departureTime} | Llegada: {flight.arrivalTime} | Duración: {flight.duration}</p>
                        <p>Clase: {flight.class} | Asientos disponibles: {flight.seatsAvailable}</p>
                      </div>
                      <div style={{ textAlign: "right" }}>
                        <p style={{ fontSize: "1.5rem", fontWeight: "bold", color: "#003366" }}>${flight.price.toLocaleString()}</p>
                        <button onClick={() => handleSelectFlight(flight)} style={buttonStyle}>Seleccionar</button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

const inputStyle = {
  padding: "0.5rem",
  border: "1px solid #ccc",
  borderRadius: "4px",
  fontSize: "1rem"
};

const buttonStyle = {
  backgroundColor: "#003366",
  color: "white",
  border: "none",
  padding: "0.75rem 1.5rem",
  borderRadius: "4px",
  cursor: "pointer",
  fontSize: "1rem"
};