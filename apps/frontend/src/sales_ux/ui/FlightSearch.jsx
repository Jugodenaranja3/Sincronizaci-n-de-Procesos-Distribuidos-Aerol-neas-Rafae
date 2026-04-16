import { useState, useEffect } from "react";
import { countriesByContinent } from "../api_state/mockData.js";
import { setApiBaseUrl, apiListAirports, apiSearchFlights, apiGenerateFlights } from "../../shared/api.js";
import { t } from "../../shared/i18n.js";
import { getMinDateForDateInput, formatFlightDate, isDateInPast } from "../../shared/dateUtils.js";
import { getNodeForContinent } from "../../shared/continentNodeMap.js";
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
  const [cachedFlightsMessage, setCachedFlightsMessage] = useState("");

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
    const { name, value } = e.target;
    
    // Validate date is not in the past
    if (name === "departureDate" && value && isDateInPast(new Date(value).getTime())) {
      alert(t("search.past_date_error", locale));
      return;
    }
    
    setSearchParams({ ...searchParams, [name]: value });
  };

  const handleSearch = async () => {
    if (!searchParams.origin || !searchParams.destination) return;

    setCachedFlightsMessage("");

    const params = {
      origin: searchParams.origin,
      destination: searchParams.destination,
    };
    if (searchParams.departureDate) {
      params.departureDate = searchParams.departureDate;
    }

    const response = await apiSearchFlights(params);
    if (response.success && Array.isArray(response.data)) {
      if (response.data.length > 0) {
        setResults(response.data);
        setCachedFlightsMessage("Se encontraron o generaron vuelos para esta ruta.");
      } else {
        const generateResponse = await apiGenerateFlights(params);
        if (generateResponse.success && Array.isArray(generateResponse.data)) {
          setResults(generateResponse.data);
          setCachedFlightsMessage(generateResponse.data.length > 0 ? "Se generaron vuelos automáticamente para esta ruta." : "No se pudieron generar vuelos.");
        } else {
          setResults([]);
          setCachedFlightsMessage("No se pudo buscar ni generar vuelos. Inténtalo de nuevo.");
        }
      }
    } else {
      setResults([]);
      setCachedFlightsMessage("No se pudo buscar vuelos. Inténtalo de nuevo.");
    }

    setSearched(true);
  };

  const handleSelectFlight = async (item) => {
    if (item?.id) {
      setSelectedFlight(item);
      return;
    }

    const origin = item.segments[0]?.originAirportCode;
    const destination = item.segments[item.segments.length - 1]?.destinationAirportCode;
    const response = await apiGenerateFlights({
      origin,
      destination,
      departureDate: searchParams.departureDate || new Date().toISOString().split('T')[0],
    });
    if (response.success && Array.isArray(response.data) && response.data.length > 0) {
      setSelectedFlight(response.data[0]);
    } else {
      alert("No se pudo generar el vuelo. Inténtalo de nuevo.");
    }
  };


  const handleBackToSearch = () => {
    setSelectedFlight(null);
  };

  const formatUtcTime = (utcMs) => {
    const localeCode = locale === "EN" ? "en-US" : "es-ES";
    return formatFlightDate(utcMs, localeCode);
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
              {selectedContinent || t("header.continent", locale)} ▾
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
                  {selectedCountry ? selectedCountry.name : t("header.country", locale)} ▾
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
          <a href="#">{t("header.trips", locale)}</a>
          <a href="#">{t("header.elite", locale)}</a>
          <a href="#">{t("header.help", locale)}</a>
        </nav>
      </header>

      <section className="search-card-wrapper" style={{ marginTop: "3rem" }}>
        <div className="search-card">
          <div className="search-tabs">
            <button
              type="button"
              className="search-tab active"
            >
              {t("search.buy", locale)}
            </button>
          </div>

          <div className="search-grid">
            <div className="field-block">
              <label htmlFor="origin">{t("search.origin", locale)}</label>
              <select
                id="origin"
                name="origin"
                value={searchParams.origin}
                onChange={handleChange}
                className="input-field"
              >
                <option value="">
                  {loadingAirports ? t("search.loading_airports", locale) : t("search.select_origin", locale)}
                </option>
                {airports.length === 0 && !loadingAirports && selectedCountry && (
                  <option value="" disabled>{t("search.no_airports", locale)}</option>
                )}
                {airports.map((airport) => (
                  <option key={airport.code} value={airport.code}>
                    {airport.code} — {airport.cityName}
                  </option>
                ))}
              </select>
            </div>

            <div className="field-block">
              <label htmlFor="destination">{t("search.destination", locale)}</label>
              <select
                id="destination"
                name="destination"
                value={searchParams.destination}
                onChange={handleChange}
                className="input-field"
              >
                <option value="">
                  {loadingAirports ? t("search.loading_airports", locale) : t("search.select_destination", locale)}
                </option>
                {airports.length === 0 && !loadingAirports && selectedCountry && (
                  <option value="" disabled>{t("search.no_airports", locale)}</option>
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
                {airportsError || t("search.error_loading_airports", locale)}
              </div>
            )}

            <div className="field-block">
              <label htmlFor="departureDate">{t("search.departure_date", locale)}</label>
              <input
                id="departureDate"
                name="departureDate"
                type="date"
                min={getMinDateForDateInput()}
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
                {t("search.search_btn", locale)}
              </button>
            </div>
          </div>
        </div>
      </section>

      {searched && (
        <section className="results-panel">
          {cachedFlightsMessage && (
            <div style={{ 
              backgroundColor: "#e3f2fd", 
              border: "1px solid #1976d2", 
              borderRadius: "4px",
              color: "#1976d2",
              padding: "0.75rem",
              marginBottom: "1rem",
              fontSize: "0.9rem"
            }}>
              ℹ️ {cachedFlightsMessage}
            </div>
          )}
          {results.length === 0 ? (
            <div className="result-card">
              <p>{t("results.no_flights", locale)}</p>
            </div>
          ) : (
            results.map((item, index) => {
              const isFlightSummary = Boolean(item?.flightCode);
              const departure = item?.scheduledDepartureUtcMs ? formatUtcTime(item.scheduledDepartureUtcMs) : "";
              const cardStyle = {
                backgroundColor: isFlightSummary ? '#ffffff' : '#FFF8F0',
                border: '2px solid #dcdcdc',
                boxShadow: '0 4px 12px rgba(0, 0, 0, 0.06)',
                borderRadius: '12px',
                padding: '1.25rem',
                marginBottom: '1.25rem',
              };

              return (
                <div key={index}>
                  <article className="result-card" style={cardStyle}>
                    <div className="result-header">
                      <div style={{ flex: 1 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '0.5rem' }}>
                          <h3 style={{ margin: 0 }}>{isFlightSummary ? item.flightCode : item.criterion}</h3>
                        </div>
                        <div className="result-meta">
                          <span><strong>{item.originAirportCode || searchParams.origin}</strong> → {item.destinationAirportCode || searchParams.destination}</span>
                          {departure ? <span>{departure}</span> : null}
                        </div>
                      </div>
                    </div>

                    <div className="result-meta" style={{ marginTop: "1rem" }}>
                      {isFlightSummary ? (
                        <>
                          <span>Precio Económica: ${item.economyPrice}</span>
                          <span>Precio Primera Clase: ${item.firstClassPrice}</span>
                          <span>Estado: {item.status}</span>
                          {item.isDirect ? (
                            <span>Vuelo Directo</span>
                          ) : (
                            <span>Vuelo con Escala{item.stopoverAirports ? `: ${item.stopoverAirports.split(',').join(' → ')}` : ''}</span>
                          )}
                        </>
                      ) : (
                        <>
                          <span>Precio Económica: ${item.totalCost}</span>
                          <span>Precio Primera Clase: ${item.totalFirstClassCost}</span>
                        </>
                      )}
                    </div>

                    {isFlightSummary ? null : (
                      <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        {(item.segments || []).map((segment, segIndex) => (
                          <div key={segIndex} style={{ color: '#555' }}>
                            {segment.originAirportCode} → {segment.destinationAirportCode}
                          </div>
                        ))}
                      </div>
                    )}

                    <button
                      type="button"
                      className="button-primary"
                      onClick={() => handleSelectFlight(item)}
                      style={{ marginTop: '1rem' }}
                    >
                      Seleccionar Vuelo
                    </button>
                  </article>
                </div>
              );
            })
          )}
        </section>
      )}

      {selectedFlight && (
        <SeatMap flight={selectedFlight} onBack={handleBackToSearch} />
      )}
    </div>
  );
}