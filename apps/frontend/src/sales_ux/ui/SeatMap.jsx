import { useState, useEffect } from "react";
import { apiGetSeats, apiCreateReservation, apiPurchaseTicket, apiGetPassengerByPassport, apiGetFlight, apiGetTicketReceipt } from "../../shared/api.js";
import TicketCard from "./TicketCard.jsx";
import { addTicketToWallet } from "../../shared/walletStorage.js";

export default function SeatMap({ flightId, onBack, selectedCountry }) {
  const [locale, setLocale] = useState("ES");
  const [seats, setSeats] = useState([]);
  const [flight, setFlight] = useState(null);
  const [selectedSeat, setSelectedSeat] = useState(null);
  const [showPurchaseModal, setShowPurchaseModal] = useState(false);
  const [seatClassFilter, setSeatClassFilter] = useState("Económica");
  const [passengerInfo, setPassengerInfo] = useState({ passportNumber: "", fullName: "", email: "" });
  const [loading, setLoading] = useState(true);
  const [purchasedTicket, setPurchasedTicket] = useState(null);
  const [showTicketModal, setShowTicketModal] = useState(false);

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);

      const seatsResponse = await apiGetSeats(flightId);
      if (seatsResponse.success) {
        setSeats(seatsResponse.data);
      } else {
        console.error("API error fetching seats:", seatsResponse.errors);
      }

      const flightResponse = await apiGetFlight(flightId);
      if (flightResponse.success) {
        setFlight(flightResponse.data);
      } else {
        console.error("API error fetching flight detail:", flightResponse.errors);
      }

      setLoading(false);
    };

    fetchData();
  }, [flightId]);

  const handleSeatClick = async (seat) => {
    setSelectedSeat(seat);
    // Try to get passenger info if passport exists
    if (passengerInfo.passportNumber) {
      const response = await apiGetPassengerByPassport(passengerInfo.passportNumber);
      if (response.success && response.data) {
        setPassengerInfo(prev => ({ ...prev, fullName: response.data.fullName, email: response.data.email || "" }));
      }
    }
    setShowPurchaseModal(true);
  };

  const handlePurchase = async (action) => {
    if (!selectedSeat || !passengerInfo.passportNumber || !passengerInfo.fullName) return;

    const payload = {
      flightId,
      seatNumber: selectedSeat.seatNumber,
      passportNumber: passengerInfo.passportNumber,
      fullName: passengerInfo.fullName,
      email: passengerInfo.email,
      entryCity: selectedCountry ? selectedCountry.name : "",
      entryNodeId: selectedCountry ? selectedCountry.node : "",
    };

    let response;
    if (action === 'comprar') {
      response = await apiPurchaseTicket(payload);
    } else {
      response = await apiCreateReservation(payload);
    }

    if (response.success) {
      // Refresh seats
      const seatsResponse = await apiGetSeats(flightId);
      if (seatsResponse.success) {
        setSeats(seatsResponse.data);
      }
      
      // If it was a purchase (comprar), fetch and display ticket
      if (action === 'comprar') {
        const ticketId = response.data?.id;
        if (ticketId) {
          const ticketResponse = await apiGetTicketReceipt(ticketId);
          if (ticketResponse.success) {
            const ticketData = ticketResponse.data;
            setPurchasedTicket(ticketData);
            
            // Add to wallet
            addTicketToWallet({
              id: ticketData.ticketId,
              ticketNumber: ticketData.ticketNumber,
              ticketStatus: ticketData.ticketStatus,
              fullName: ticketData.fullName,
              email: ticketData.email,
              passportNumber: ticketData.passportNumber,
              flightCode: ticketData.flightCode,
              originAirportCode: ticketData.originAirportCode,
              destinationAirportCode: ticketData.destinationAirportCode,
              scheduledDepartureUtcMs: ticketData.scheduledDepartureUtcMs,
              seatNumber: ticketData.seatNumber,
              seatClass: ticketData.seatClass,
              pricePaid: ticketData.pricePaid,
              issuedAtUtcMs: ticketData.issuedAtUtcMs,
            });
            
            setShowTicketModal(true);
          }
        }
      }
      
      setShowPurchaseModal(false);
      setSelectedSeat(null);
      if (action === 'reservar') {
        alert('Reserva exitosa');
      }
    } else {
      alert(`Error: ${response.errors[0].message}`);
    }
  };

  const getSeatColor = (seatState) => {
    switch (seatState) {
      case 'AVAILABLE': return '#4CAF50';
      case 'RESERVED': return '#FFC107';
      case 'SOLD': return '#F44336';
      case 'REFUND_PENDING': return '#FF9800';
      case 'REFUNDED_AVAILABLE': return '#2196F3';
      default: return '#9E9E9E';
    }
  };

  if (loading) return <div>Cargando asientos...</div>;

  const filteredSeats = seats.filter(s => s.seatClass === (seatClassFilter === "Económica" ? "ECONOMY" : "FIRST"));
  
  // Parsear seatNumber (ej: "10A" -> row: 10, col: A)
  const seatsWithParsing = filteredSeats.map(s => {
    const match = s.seatNumber.match(/^(\d+)([A-F])$/);
    return {
      ...s,
      row: match ? parseInt(match[1]) : 1,
      col: match ? match[2] : "",
    };
  });

  const maxRow = seatsWithParsing.length > 0 ? Math.max(...seatsWithParsing.map(s => s.row)) : 0;
  
  // Agrupar asientos por fila
  const rows = [];
  for (let row = 1; row <= maxRow; row++) {
    const rowSeats = seatsWithParsing.filter(s => s.row === row);
    if (rowSeats.length > 0) {
      rows.push(rowSeats);
    }
  }

  return (
    <div style={{ fontFamily: "Inter, system-ui, sans-serif", backgroundColor: "#eef2f7", minHeight: "100vh" }}>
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

      <div style={{ maxWidth: "1000px", margin: "2rem auto", padding: "0 2rem" }}>
        <div style={{ marginBottom: "2rem" }}>
          <h2 style={{ color: "var(--primary)", marginBottom: "0.5rem" }}>
            Selección de Asientos - {flight?.flightCode || "Vuelo"}
          </h2>
          <p style={{ color: "var(--muted)", margin: 0 }}>
            {flight?.originAirportCode || "--"} → {flight?.destinationAirportCode || "--"} | {flight?.scheduledDepartureUtcMs ? new Date(flight.scheduledDepartureUtcMs).toLocaleString("es-ES", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" }) : "Hora no disponible"}
          </p>
        </div>

        <div className="search-card" style={{ padding: "2rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "2rem" }}>
            <h3 style={{ margin: 0, color: "var(--text)" }}>Mapa de Asientos</h3>
            <select
              value={seatClassFilter}
              onChange={(e) => setSeatClassFilter(e.target.value)}
              style={{
                padding: "0.75rem 1.5rem",
                borderRadius: "12px",
                border: "1px solid var(--border)",
                backgroundColor: "white",
                fontSize: "0.95rem"
              }}
            >
              <option value="Económica">Clase Económica</option>
              <option value="Primera Clase">Primera Clase</option>
            </select>
          </div>

          {/* Leyenda de asientos */}
          <div style={{ display: "flex", justifyContent: "center", gap: "2rem", marginBottom: "2rem" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <div style={{ width: "24px", height: "24px", backgroundColor: "#4CAF50", borderRadius: "6px" }}></div>
              <span style={{ fontSize: "0.9rem" }}>Disponible</span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <div style={{ width: "24px", height: "24px", backgroundColor: "#FFC107", borderRadius: "6px" }}></div>
              <span style={{ fontSize: "0.9rem" }}>Reservado</span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <div style={{ width: "24px", height: "24px", backgroundColor: "#F44336", borderRadius: "6px" }}></div>
              <span style={{ fontSize: "0.9rem" }}>Comprado</span>
            </div>
          </div>

          {/* Indicador de frente del avión */}
          <div style={{ 
            textAlign: "center", 
            marginBottom: "1rem",
            padding: "0.5rem",
            backgroundColor: "rgba(0,51,102,0.05)",
            borderRadius: "8px",
            fontSize: "0.85rem",
            color: "var(--muted)"
          }}>
            ⬆️ Frente del avión
          </div>

          {/* Mapa de asientos */}
          <div style={{ marginBottom: "2rem" }}>
            {rows.map((rowSeats, idx) => (
              <div key={idx} style={{ 
                display: "flex", 
                justifyContent: "center", 
                alignItems: "center",
                marginBottom: "0.5rem",
                gap: "1rem"
              }}>
                <span style={{ 
                  width: "30px", 
                  textAlign: "right",
                  fontSize: "0.85rem",
                  color: "var(--muted)",
                  fontWeight: "600"
                }}>
                  {rowSeats[0]?.row}
                </span>
                
                {/* Grupo izquierdo (A, B, C) */}
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  {rowSeats.filter(s => ['A', 'B', 'C'].includes(s.col)).map(seat => (
                    <button
                      key={seat.id}
                      onClick={() => handleSeatClick(seat)}
                      style={{
                        width: "40px",
                        height: "40px",
                        backgroundColor: getSeatColor(seat.seatState),
                        border: "2px solid white",
                        borderRadius: "8px",
                        cursor: seat.seatState === "AVAILABLE" ? "pointer" : "not-allowed",
                        color: "white",
                        fontSize: "0.85rem",
                        fontWeight: "bold",
                        boxShadow: "0 2px 4px rgba(0,0,0,0.1)",
                        transition: "transform 0.2s",
                        opacity: seat.seatState === "AVAILABLE" ? 1 : 0.7,
                      }}
                      onMouseEnter={(e) => e.currentTarget.style.transform = "scale(1.05)"}
                      onMouseLeave={(e) => e.currentTarget.style.transform = "scale(1)"}
                      disabled={seat.seatState !== "AVAILABLE"}
                    >
                      {seat.col}
                    </button>
                  ))}
                </div>

                {/* Pasillo */}
                <div style={{ width: "20px" }}></div>

                {/* Grupo derecho (D, E, F) */}
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  {rowSeats.filter(s => ['D', 'E', 'F'].includes(s.col)).map(seat => (
                    <button
                      key={seat.id}
                      onClick={() => handleSeatClick(seat)}
                      style={{
                        width: "40px",
                        height: "40px",
                        backgroundColor: getSeatColor(seat.seatState),
                        border: "2px solid white",
                        borderRadius: "8px",
                        cursor: seat.seatState === "AVAILABLE" ? "pointer" : "not-allowed",
                        color: "white",
                        fontSize: "0.85rem",
                        fontWeight: "bold",
                        boxShadow: "0 2px 4px rgba(0,0,0,0.1)",
                        transition: "transform 0.2s",
                        opacity: seat.seatState === "AVAILABLE" ? 1 : 0.7,
                      }}
                      onMouseEnter={(e) => e.currentTarget.style.transform = "scale(1.05)"}
                      onMouseLeave={(e) => e.currentTarget.style.transform = "scale(1)"}
                      disabled={seat.seatState !== "AVAILABLE"}
                    >
                      {seat.col}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>

          <div style={{ display: "flex", justifyContent: "center" }}>
            <button 
              onClick={onBack} 
              className="button-primary"
              style={{ minWidth: "200px" }}
            >
              Volver a Búsqueda
            </button>
          </div>
        </div>
      </div>

      {showPurchaseModal && (
        <PurchaseModal
          seat={selectedSeat}
          onPurchase={handlePurchase}
          onClose={() => setShowPurchaseModal(false)}
          passengerInfo={passengerInfo}
          setPassengerInfo={setPassengerInfo}
        />
      )}

      {showTicketModal && purchasedTicket && (
        <div style={{
          position: "fixed",
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: "rgba(0, 0, 0, 0.6)",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          zIndex: 2000,
          padding: "1rem",
        }}>
          <div style={{
            background: "white",
            borderRadius: "12px",
            padding: "2rem",
            maxWidth: "600px",
            maxHeight: "90vh",
            overflowY: "auto",
            boxShadow: "0 10px 40px rgba(0, 0, 0, 0.3)",
          }}>
            <h2 style={{ marginTop: 0, marginBottom: "1rem", color: "#2c3e50" }}>
              ✅ ¡Compra Exitosa!
            </h2>
            <p style={{ marginBottom: "1.5rem", color: "#555" }}>
              Tu boleto ha sido emitido. Puedes descargarlo como PDF o guardarlo en tu billetera.
            </p>
            
            <TicketCard
              ticket={purchasedTicket}
              locale={locale}
              onCancelled={() => setShowTicketModal(false)}
            />
            
            <div style={{
              display: "flex",
              gap: "1rem",
              marginTop: "1.5rem",
              justifyContent: "center",
            }}>
              <button
                onClick={() => setShowTicketModal(false)}
                style={{
                  padding: "0.75rem 1.5rem",
                  backgroundColor: "#3498db",
                  color: "white",
                  border: "none",
                  borderRadius: "6px",
                  fontSize: "1rem",
                  fontWeight: "600",
                  cursor: "pointer",
                }}
              >
                Continuar Buscando
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function PurchaseModal({ seat, onPurchase, onClose, passengerInfo, setPassengerInfo }) {
  const handleInputChange = (e) => {
    setPassengerInfo({ ...passengerInfo, [e.target.name]: e.target.value });
  };

  return (
    <div style={{
      position: "fixed",
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: "rgba(0,0,0,0.5)",
      display: "flex",
      justifyContent: "center",
      alignItems: "center",
      zIndex: 1000
    }}>
      <div style={{
        backgroundColor: "white",
        padding: "2rem",
        borderRadius: "16px",
        maxWidth: "450px",
        width: "90%",
        boxShadow: "0 20px 40px rgba(0,0,0,0.2)"
      }}>
        <h3 style={{ marginTop: 0, color: "var(--primary)" }}>Detalles del Asiento {seat.seatNumber}</h3>
        <div style={{ marginBottom: "1.5rem" }}>
          <p style={{ margin: "0.5rem 0" }}><strong>Clase:</strong> {seat.seatClass}</p>
          <p style={{ margin: "0.5rem 0" }}>
            <strong>Estado:</strong> {
              seat.seatState === 'RESERVED' ? 'Reservado' : 
              seat.seatState === 'SOLD' ? 'Comprado' : 
              'Disponible'
            }
          </p>
        </div>

        <input
          type="text"
          name="passportNumber"
          placeholder="Número de Pasaporte"
          value={passengerInfo.passportNumber}
          onChange={handleInputChange}
          style={{
            width: "100%",
            padding: "0.75rem",
            border: "1px solid var(--border)",
            borderRadius: "8px",
            marginBottom: "1rem",
            fontSize: "1rem"
          }}
        />
        <input
          type="text"
          name="fullName"
          placeholder="Nombre Completo"
          value={passengerInfo.fullName}
          onChange={handleInputChange}
          style={{
            width: "100%",
            padding: "0.75rem",
            border: "1px solid var(--border)",
            borderRadius: "8px",
            marginBottom: "1rem",
            fontSize: "1rem"
          }}
        />
        <input
          type="email"
          name="email"
          placeholder="Correo Electrónico"
          value={passengerInfo.email}
          onChange={handleInputChange}
          style={{
            width: "100%",
            padding: "0.75rem",
            border: "1px solid var(--border)",
            borderRadius: "8px",
            marginBottom: "1.5rem",
            fontSize: "1rem"
          }}
        />

        <div style={{ display: "flex", gap: "1rem", justifyContent: "flex-end" }}>
          <button 
            onClick={() => onPurchase('comprar')} 
            className="button-primary"
            style={{ flex: 1 }}
            disabled={!passengerInfo.passportNumber || !passengerInfo.fullName}
          >
            Comprar
          </button>
          <button 
            onClick={() => onPurchase('reservar')} 
            style={{
              flex: 1,
              backgroundColor: "#FFC107",
              color: "#333",
              border: "none",
              padding: "0.75rem",
              borderRadius: "8px",
              cursor: "pointer",
              fontWeight: "bold"
            }}
            disabled={!passengerInfo.passportNumber || !passengerInfo.fullName}
          >
            Reservar
          </button>
          <button 
            onClick={onClose} 
            style={{
              padding: "0.75rem 1.5rem",
              backgroundColor: "#6c757d",
              color: "white",
              border: "none",
              borderRadius: "8px",
              cursor: "pointer",
              fontWeight: "bold"
            }}
          >
            Cancelar
          </button>
        </div>
      </div>
    </div>
  );
}