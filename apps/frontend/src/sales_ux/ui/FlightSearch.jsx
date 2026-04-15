import { useState, useEffect } from "react";
import { countriesByContinent } from "../api_state/mockData.js";
import { setApiBaseUrl, apiListAirports, apiSearchFlights } from "../../shared/api.js";
import SeatMap from "./SeatMap.jsx";

export default function FlightSearch() {
  const [locale, setLocale] = useState("ES");
  const [selectedContinent, setSelectedContinent] = useState("");
  const [selectedCountry, setSelectedCountry] = useState(null);
  const [showContinentDropdown, setShowContinentDropdown] = useState(false);
  const [showCountryDropdown, setShowCountryDropdown] = useState(false);
  const [searchParams, setSearchParams] = useState({
    origin: "",
    destination: "",
    departureDate: ""
  });
  const [results, setResults] = useState([]);
  const [searched, setSearched] = useState(false);
  const [selectedFlight, setSelectedFlight] = useState(null);
  const [airports, setAirports] = useState([]);
  const [loadingAirports, setLoadingAirports] = useState(false);
  const [airportsError, setAirportsError] = useState("");

  useEffect(() => {
    const fetchAirports = async () => {
      setLoadingAirports(true);
      setAirportsError("");
      const response = await apiListAirports();
      if (response.success && Array.isArray(response.data)) {
        const airportList = response.data.map((airport) => ({
          code: airport.code,
          cityName: airport.cityName,
          countryCode: airport.countryCode,
          utcOffsetMinutes: airport.utcOffsetMinutes,
          isActive: airport.isActive,
        }));
        setAirports(airportList);
      } else {
        setAirports([]);
        setAirportsError(response.errors?.[0]?.message || "No se pudieron cargar los aeropuertos.");
      }
      setLoadingAirports(false);
    };

    fetchAirports();
  }, [selectedCountry]);

  const handleChange = (e) => {
    setSearchParams({ ...searchParams, [e.target.name]: e.target.value });
  };

  const handleSearch = async () => {
    if (!searchParams.origin || !searchParams.destination) return;

    const response = await apiSearchFlights({
      origin: searchParams.origin,
      destination: searchParams.destination,
      limit: 50,
    });

    if (response.success) {
      setResults(response.data || []);
    } else {
      setResults([]);
    }

    setSearched(true);
  };

  const handleSelectFlight = (flight) => {
    setSelectedFlight(flight);
  };

  const handleBackToSearch = () => {
    setSelectedFlight(null);
  };

  const formatUtcTime = (utcMs) => {
    if (!utcMs) return "N/A";
    const date = new Date(utcMs);
    return date.toLocaleString("es-ES", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  if (selectedFlight) {
    return <SeatMap flightId={selectedFlight.id} onBack={handleBackToSearch} selectedCountry={selectedCountry} />;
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
          <select 
            value={locale} 
            onChange={(e) => setLocale(e.target.value)}
            style={{
              padding: "0.4rem 0.6rem",
              borderRadius: "4px",
              border: "1px solid var(--primary)",
              backgroundColor: "white",
              color: "var(--primary)",
              fontWeight: "600",
              cursor: "pointer",
              fontSize: "0.9rem"
            }}
          >
            <option value="ES">Español</option>
            <option value="EN">English</option>
          </select>
          <div className="country-selector">
            <span 
              className="country-pill" 
              onClick={() => setShowContinentDropdown(!showContinentDropdown)}
              style={{ cursor: 'pointer' }}
            >
              {selectedContinent || "Seleccionar Continente"} ▾
            </span>
            {showContinentDropdown && (
              <div className="country-dropdown">
                {Object.keys(countriesByContinent).map((continent) => (
                  <div
                    key={continent}
                    className="country-option"
                    onClick={() => {
                      setSelectedContinent(continent);
                      setSelectedCountry(null);
                      setShowContinentDropdown(false);
                      setShowCountryDropdown(true);
                    }}
                  >
                    {continent}
                  </div>
                ))}
              </div>
            )}
            {selectedContinent && (
              <>
                <span 
                  className="country-pill" 
                  onClick={() => setShowCountryDropdown(!showCountryDropdown)}
                  style={{ cursor: 'pointer', marginLeft: '0.5rem' }}
                >
                  {selectedCountry ? selectedCountry.name : "Seleccionar País"} ▾
                </span>
                {showCountryDropdown && (
                  <div className="country-dropdown">
                    {countriesByContinent[selectedContinent].map((country) => (
                      <div
                        key={country.code}
                        className="country-option"
                        onClick={() => {
                          setSelectedCountry(country);
                          setApiBaseUrl(country.node);
                          setShowCountryDropdown(false);
                        }}
                      >
                        <span>{country.flag}</span>
                        <span>{country.name}</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
          <a href="#">Viajes</a>
          <a href="#">Elévate</a>
          <a href="#">Centro de Ayuda</a>
        </nav>
      </header>

      <section className="search-card-wrapper" style={{ marginTop: "3rem" }}>
        <div className="search-card">
          <div className="search-tabs">
            <button
              type="button"
              className="search-tab active"
            >
              Compra
            </button>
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
                <option value="">
                  {loadingAirports ? "Cargando aeropuertos..." : "Selecciona origen"}
                </option>
                {airports.length === 0 && !loadingAirports && selectedCountry && (
                  <option value="" disabled>No hay aeropuertos disponibles</option>
                )}
                {airports.map((airport) => (
                  <option key={airport.code} value={airport.code}>
                    {airport.code} — {airport.cityName}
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
                <option value="">
                  {loadingAirports ? "Cargando aeropuertos..." : "Selecciona destino"}
                </option>
                {airports.length === 0 && !loadingAirports && selectedCountry && (
                  <option value="" disabled>No hay aeropuertos disponibles</option>
                )}
                {airports.map((airport) => (
                  <option key={airport.code} value={airport.code}>
                    {airport.code} — {airport.cityName}
                  </option>
                ))}
              </select>
            </div>

            {airports.length === 0 && !loadingAirports && (
              <div style={{ fontSize: '0.85rem', color: '#666', marginTop: '0.5rem' }}>
                {airportsError || "No se han cargado aeropuertos. Selecciona un país y espera a que termine la carga."}
              </div>
            )}

            <div className="field-block">
              <label htmlFor="departureDate">Fecha de vuelo</label>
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
              <label>&nbsp;</label>
              <button
                type="button"
                className="button-primary"
                onClick={handleSearch}
                disabled={!searchParams.origin || !searchParams.destination || airports.length === 0}
              >
                Buscar vuelo
              </button>
            </div>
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
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '0.5rem' }}>
                      <h3 style={{ margin: 0 }}>{flight.flightCode}</h3>
                      <span style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.5rem',
                        color: '#555',
                        fontSize: '0.9rem',
                      }}>
                        {flight.status || 'Status desconocido'}
                      </span>
                    </div>
                    <div className="result-meta">
                      <span><strong>{flight.originAirportCode}</strong> → {flight.destinationAirportCode}</span>
                      <span>Salida {formatUtcTime(flight.scheduledDepartureUtcMs)}</span>
                    </div>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <p style={{ margin: 0, fontSize: "1.25rem", fontWeight: 700, color: "var(--primary)" }}>
                      {flight.status === 'CANCELLED' ? 'Cancelado' : 'Disponible'}
                    </p>
                    <small style={{ color: "var(--muted)" }}>{flight.status || 'Estado de vuelo'}</small>
                  </div>
                </div>

                <div className="result-meta" style={{ marginTop: "1rem" }}>
                  <span>Vuelo: {flight.flightCode}</span>
                  <span>Estado: {flight.status || 'N/A'}</span>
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