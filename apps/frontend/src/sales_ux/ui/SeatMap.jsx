import { useState, useEffect } from "react";
import { loadSeats, saveSeats, mockFlights } from "../api_state/mockData.js";

export default function SeatMap({ flightId, onBack }) {
  const [seats, setSeats] = useState([]);
  const [selectedSeat, setSelectedSeat] = useState(null);
  const [showPurchaseModal, setShowPurchaseModal] = useState(false);
  const [seatClassFilter, setSeatClassFilter] = useState("Económica");

  useEffect(() => {
    const loadedSeats = loadSeats(flightId);
    setSeats(loadedSeats);
  }, [flightId]);

  const flight = mockFlights.find(f => f.id === flightId);

  const handleSeatClick = (seat) => {
    setSelectedSeat(seat);
    setShowPurchaseModal(true);
  };

  const handlePurchase = (action, name, nit) => {
    const updatedSeats = seats.map(s =>
      s.id === selectedSeat.id ? { ...s, status: action === 'comprar' ? 'purchased' : 'reserved', name, nit } : s
    );
    setSeats(updatedSeats);
    saveSeats(flightId, updatedSeats);
    setShowPurchaseModal(false);
    setSelectedSeat(null);
  };

  const handleCancel = () => {
    const updatedSeats = seats.map(s =>
      s.id === selectedSeat.id ? { ...s, status: 'available', name: '', nit: '' } : s
    );
    setSeats(updatedSeats);
    saveSeats(flightId, updatedSeats);
    setShowPurchaseModal(false);
    setSelectedSeat(null);
  };

  const getSeatColor = (status) => {
    switch (status) {
      case 'available': return '#4CAF50'; // green
      case 'reserved': return '#FFC107'; // yellow
      case 'purchased': return '#F44336'; // red
      default: return '#9E9E9E';
    }
  };

  return (
    <div style={{ fontFamily: "Arial, sans-serif", backgroundColor: "#f5f5f5", minHeight: "100vh", padding: "2rem" }}>
      <header style={{ backgroundColor: "#003366", color: "white", padding: "1rem", textAlign: "center", marginBottom: "2rem" }}>
        <h1>Selección de Asientos - {flight.flightNumber}</h1>
        <p>{flight.origin} → {flight.destination} | {flight.departureTime}</p>
      </header>

      <div style={{ maxWidth: "800px", margin: "0 auto", backgroundColor: "white", padding: "2rem", borderRadius: "8px", boxShadow: "0 2px 10px rgba(0,0,0,0.1)" }}>
        <h2>Mapa de Asientos</h2>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem", marginBottom: "1rem" }}>
          <div style={{ fontSize: "0.9rem", color: "#333" }}>
            Selecciona clase:
          </div>
          <select
            value={seatClassFilter}
            onChange={(e) => setSeatClassFilter(e.target.value)}
            style={{ padding: "0.75rem 1rem", borderRadius: "12px", border: "1px solid #cbd5e1", minWidth: "200px" }}
          >
            <option value="Económica">Económica</option>
            <option value="Primera Clase">Primera Clase</option>
          </select>
        </div>
        <div style={{ display: "flex", justifyContent: "center", marginBottom: "1rem" }}>
          <div style={{ fontSize: "0.8rem", color: "#666" }}>Frente del avión</div>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: "0.5rem", justifyItems: "center" }}>
          {Array.from({ length: Math.ceil(seats.length / 6) }, (_, rowIndex) => (
            <div key={rowIndex} style={{ display: "contents" }}>
              {['A', 'B', 'C', 'D', 'E', 'F'].map(seatLetter => {
                const seat = seats.find(s => s.row === rowIndex + 1 && s.seat === seatLetter);
                if (!seat || seat.seatClass !== seatClassFilter) return <div key={seatLetter}></div>;
                return (
                  <button
                    key={seat.id}
                    onClick={() => handleSeatClick(seat)}
                    style={{
                      width: "40px",
                      height: "40px",
                      backgroundColor: getSeatColor(seat.status),
                      border: "1px solid #ccc",
                      borderRadius: "4px",
                      cursor: "pointer",
                      color: "white",
                      fontSize: "0.8rem",
                      fontWeight: "bold"
                    }}
                  >
                    {seat.seat}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
        <div style={{ display: "flex", justifyContent: "center", marginTop: "1rem", gap: "1rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <div style={{ width: "20px", height: "20px", backgroundColor: "#4CAF50", borderRadius: "2px" }}></div>
            <span>Disponible</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <div style={{ width: "20px", height: "20px", backgroundColor: "#FFC107", borderRadius: "2px" }}></div>
            <span>Reservado</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <div style={{ width: "20px", height: "20px", backgroundColor: "#F44336", borderRadius: "2px" }}></div>
            <span>Comprado</span>
          </div>
        </div>
        <button onClick={onBack} style={{ ...buttonStyle, marginTop: "2rem" }}>Volver a Búsqueda</button>
      </div>

      {showPurchaseModal && (
        <PurchaseModal
          seat={selectedSeat}
          flight={flight}
          onPurchase={handlePurchase}
          onCancel={handleCancel}
          onClose={() => setShowPurchaseModal(false)}
        />
      )}
    </div>
  );
}

function PurchaseModal({ seat, flight, onPurchase, onCancel, onClose }) {
  const [name, setName] = useState(seat.name || "");
  const [nit, setNit] = useState(seat.nit || "");

  const isOccupied = seat.status === 'reserved' || seat.status === 'purchased';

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
      alignItems: "center"
    }}>
      <div style={{
        backgroundColor: "white",
        padding: "2rem",
        borderRadius: "8px",
        maxWidth: "400px",
        width: "100%"
      }}>
        <h3>Detalles del Asiento {seat.id}</h3>
        <p>Vuelo: {flight.flightNumber} - {flight.origin} → {flight.destination}</p>
        <p>Clase de asiento: {seat.seatClass}</p>
        <p>Precio: ${flight.price.toLocaleString()}</p>
        <p>Estado: {seat.status === 'reserved' ? 'Reservado' : seat.status === 'purchased' ? 'Comprado' : 'Disponible'}</p>
        <input
          type="text"
          placeholder="Nombre Completo"
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={isOccupied}
          style={{ ...inputStyle, width: "100%", marginBottom: "1rem" }}
        />
        <input
          type="text"
          placeholder="NIT"
          value={nit}
          onChange={(e) => setNit(e.target.value)}
          disabled={isOccupied}
          style={{ ...inputStyle, width: "100%", marginBottom: "1rem" }}
        />
        <div style={{ display: "flex", gap: "1rem", justifyContent: "center" }}>
          {!isOccupied ? (
            <>
              <button onClick={() => onPurchase('comprar', name, nit)} style={buttonStyle}>Comprar</button>
              <button onClick={() => onPurchase('reservar', name, nit)} style={buttonStyle}>Reservar</button>
            </>
          ) : (
            <button onClick={onCancel} style={buttonStyle}>Anular {seat.status === 'reserved' ? 'Reserva' : 'Compra'}</button>
          )}
          <button onClick={onClose} style={{ ...buttonStyle, backgroundColor: "#666" }}>Cerrar</button>
        </div>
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