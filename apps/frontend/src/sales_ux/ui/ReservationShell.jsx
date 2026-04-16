import { useMemo, useState } from "react";
import { useSalesRoutePlanning, useFlightSeatSelection } from "../api_state/salesState.js";

const AIRPORT_CODES = [
  "ATL", "PEK", "LON", "MAD", "DXB", "SIN", "TYO", "LAX", "FRA", "CAN", "SAO", "IST", "AMS", "PAR",
];

export default function ReservationShell() {
  const [origin, setOrigin] = useState("ATL");
  const [destination, setDestination] = useState("LON");
  const [selectedFlightId, setSelectedFlightId] = useState(null);
  const [selectedRouteKey, setSelectedRouteKey] = useState(null);

  const searchState = useSalesRoutePlanning();
  const seatState = useFlightSeatSelection(selectedFlightId);

  const selectedSeat = useMemo(
    () => seatState.availableSeats[0] || null,
    [seatState.availableSeats]
  );

  async function handleSearch() {
    setSelectedFlightId(null);
    await searchState.runSearch({ origin, destination, limitPerSegment: 10 });
  }

  async function handleReserveSample() {
    if (!seatState.flight || !selectedSeat) return;
    const payload = {
      flightId: seatState.flight.id,
      seatNumber: selectedSeat.seatNumber,
      passportNumber: "AUTO-UX-001",
      fullName: "Usuario Demo",
      email: "demo@arp.local",
      entryCity: origin,
      entryNodeId: "NODE_1",
    };
    const env = await seatState.reserve(payload);
    alert(env.success ? `Reserva OK: ${env.data?.id}` : `Error: ${env.message}`);
  }

  async function handlePurchaseSample() {
    if (!seatState.flight || !selectedSeat) return;
    const payload = {
      flightId: seatState.flight.id,
      seatNumber: selectedSeat.seatNumber,
      passportNumber: "AUTO-UX-001",
      fullName: "Usuario Demo",
      email: "demo@arp.local",
      entryCity: origin,
      entryNodeId: "NODE_1",
    };
    const env = await seatState.purchase(payload);
    alert(env.success ? `Compra OK: ${env.data?.ticketNumber || env.data?.id}` : `Error: ${env.message}`);
  }

  function handleSelectSegmentFlight(routeKey, flightId) {
    setSelectedRouteKey(routeKey);
    setSelectedFlightId(flightId);
  }

  return (
    <div style={{ padding: "1rem" }}>
      <h2>Compra de vuelos (flujo real)</h2>
      <p style={{ marginTop: 0, opacity: 0.8 }}>
        Busqueda basada en rutas optimas. Selecciona una opcion de viaje, luego un vuelo real por tramo.
      </p>

      <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
        <select value={origin} onChange={(e) => setOrigin(e.target.value)}>
          {AIRPORT_CODES.map((code) => <option key={code} value={code}>{code}</option>)}
        </select>
        <select value={destination} onChange={(e) => setDestination(e.target.value)}>
          {AIRPORT_CODES.map((code) => <option key={code} value={code}>{code}</option>)}
        </select>
        <button onClick={handleSearch}>Buscar opciones de viaje</button>
      </div>

      {searchState.loading && <p>Calculando rutas y vuelos por tramo...</p>}
      {searchState.error && <p style={{ color: "red" }}>{searchState.error}</p>}

      {searchState.itineraries.length > 0 && (
        <div>
          <h3>Opciones de viaje</h3>
          <div style={{ display: "grid", gap: "0.75rem" }}>
            {searchState.itineraries.map((route, routeIndex) => {
              const routeKey = `${route.criterion}-${routeIndex}`;
              return (
                <div key={routeKey} style={{ border: "1px solid #ddd", borderRadius: "8px", padding: "0.75rem" }}>
                  <p style={{ margin: "0 0 0.4rem 0", fontWeight: 700 }}>
                    {route.criterion} | Costo ECO: {route.totalCost} | Costo FIRST: {route.totalFirstClassCost} | Tiempo: {route.totalTimeMinutes} min
                  </p>
                  {!route.hasFlightsForAllSegments && (
                    <p style={{ margin: "0 0 0.4rem 0", color: "#b45309" }}>
                      Esta ruta existe en matriz, pero algun tramo no tiene vuelos operativos ahora.
                    </p>
                  )}

                  <div style={{ display: "grid", gap: "0.45rem" }}>
                    {route.segments.map((segment, segIndex) => (
                      <div key={`${routeKey}-seg-${segIndex}`} style={{ border: "1px dashed #cbd5e1", borderRadius: "6px", padding: "0.5rem" }}>
                        <p style={{ margin: "0 0 0.35rem 0", fontWeight: 600 }}>
                          Tramo {segIndex + 1}: {segment.originAirportCode} -&gt; {segment.destinationAirportCode}
                        </p>

                        {segment.flights.length === 0 && (
                          <p style={{ margin: 0, color: "#b91c1c" }}>Sin vuelos disponibles para este tramo.</p>
                        )}

                        {segment.flights.length > 0 && (
                          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
                            {segment.flights.map((f) => (
                              <button
                                key={f.id}
                                onClick={() => handleSelectSegmentFlight(routeKey, f.id)}
                                style={{
                                  border: "1px solid #cbd5e1",
                                  borderRadius: "6px",
                                  padding: "0.35rem 0.45rem",
                                  background:
                                    selectedFlightId === f.id && selectedRouteKey === routeKey
                                      ? "#dbeafe"
                                      : "#fff",
                                  cursor: "pointer",
                                }}
                              >
                                {f.flightCode} | {new Date(f.scheduledDepartureUtcMs).toLocaleString("es-ES")}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {selectedFlightId && (
        <div style={{ marginTop: "1rem" }}>
          <h3>Vuelo seleccionado para compra</h3>
          {seatState.loading && <p>Cargando asientos...</p>}
          {seatState.error && <p style={{ color: "red" }}>{seatState.error}</p>}
          {seatState.flight && (
            <>
              <p>
                {seatState.flight.flightCode} | {seatState.flight.originAirportCode} -&gt; {seatState.flight.destinationAirportCode}
              </p>
              <p>Asientos disponibles: {seatState.availableSeats.length}</p>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button onClick={handleReserveSample} disabled={!selectedSeat}>Reservar asiento disponible</button>
                <button onClick={handlePurchaseSample} disabled={!selectedSeat}>Comprar asiento disponible</button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
