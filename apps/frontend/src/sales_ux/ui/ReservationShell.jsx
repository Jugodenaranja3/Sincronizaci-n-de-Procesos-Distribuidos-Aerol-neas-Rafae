import { useMemo, useState, useEffect } from "react";
import { useSalesRoutePlanning, useFlightSeatSelection } from "../api_state/salesState.js";

const AIRPORT_CODES = [
  "ATL", "PEK", "LON", "MAD", "DXB", "SIN", "TYO", "LAX", "FRA", "CAN", "SAO", "IST", "AMS", "PAR", "DFW",
];

const ENTRY_CONTEXT_STORAGE_KEY = "arp.entry.context.v1";

const ENTRY_CONTEXT_OPTIONS = [
  {
    entryNodeId: "NODE_1",
    entryCity: "La Paz",
    titleEs: "Bolivia",
    titleEn: "Bolivia",
    subtitle: "NODE_1",
  },
  {
    entryNodeId: "NODE_2",
    entryCity: "Kyiv",
    titleEs: "Ucrania",
    titleEn: "Ukraine",
    subtitle: "NODE_2",
  },
  {
    entryNodeId: "NODE_3",
    entryCity: "Beijing",
    titleEs: "China",
    titleEn: "China",
    subtitle: "NODE_3",
  },
];

const DESTINATIONS_DATA = [
  { id: "ATL", name: "Atlanta", desc: "El hub aéreo más transitado del mundo", img: "https://images.unsplash.com/photo-1579548480374-6019a3bba61d?q=80&w=800&auto=format&fit=crop" },
  { id: "PEK", name: "Pekín", desc: "Tradición milenaria y futuro en una ciudad", img: "https://images.unsplash.com/photo-1508804185872-d7badad00f7d?q=80&w=800&auto=format&fit=crop" },
  { id: "LON", name: "Londres", desc: "Capital histórica y cultura vibrante", img: "https://images.unsplash.com/photo-1513635269975-59693e0cd156?q=80&w=800&auto=format&fit=crop" },
  { id: "MAD", name: "Madrid", desc: "Arte, gastronomía exquisita y elegancia", img: "https://images.unsplash.com/photo-1543783207-ec64e4d95325?q=80&w=800&auto=format&fit=crop" },
  { id: "DXB", name: "Dubái", desc: "Lujo, arquitectura y modernidad infinita", img: "https://images.unsplash.com/photo-1512453979798-5ea266f8880c?q=80&w=800&auto=format&fit=crop" },
  { id: "SIN", name: "Singapur", desc: "Tecnología, jardines y progreso asombroso", img: "https://images.unsplash.com/photo-1525625293386-3f8f99389edd?q=80&w=800&auto=format&fit=crop" },
  { id: "TYO", name: "Tokio", desc: "Neón, tradición milenaria y tecnología", img: "https://images.unsplash.com/photo-1503899036084-c55cdd92da26?q=80&w=800&auto=format&fit=crop" },
  { id: "LAX", name: "Los Ángeles", desc: "Playa, compras y vida nocturna de película", img: "https://images.unsplash.com/photo-1542099684-0b4458316c02?q=80&w=800&auto=format&fit=crop" },
  { id: "FRA", name: "Fráncfort", desc: "Motor financiero con encanto clásico", img: "https://images.unsplash.com/photo-1582231221160-2d2ad31ba6e3?q=80&w=800&auto=format&fit=crop" },
  { id: "CAN", name: "Guangzhou", desc: "Centro comercial e innovación asiática", img: "https://images.unsplash.com/photo-1628114682414-0e31fed0c868?q=80&w=800&auto=format&fit=crop" },
  { id: "SAO", name: "São Paulo", desc: "Metrópolis vibrante y rica cultura latina", img: "https://images.unsplash.com/photo-1483729558449-99ef09a8c325?q=80&w=800&auto=format&fit=crop" },
  { id: "IST", name: "Estambul", desc: "Un puente místico entre Europa y Asia", img: "https://images.unsplash.com/photo-1524231757912-21f4fe3a088f?q=80&w=800&auto=format&fit=crop" },
  { id: "AMS", name: "Ámsterdam", desc: "Canales mágicos y espíritu libre", img: "https://images.unsplash.com/photo-1512470876302-972faa2aa9a4?q=80&w=800&auto=format&fit=crop" },
  { id: "PAR", name: "París", desc: "La capital mundial de la moda y el amor", img: "https://images.unsplash.com/photo-1502602898657-3e90761e6878?q=80&w=800&auto=format&fit=crop" }
];

export default function ReservationShell() {
  const [origin, setOrigin] = useState("ATL");
  const [destination, setDestination] = useState("LON");
  const [travelDate, setTravelDate] = useState(() => {
    const now = new Date();
    const y = now.getUTCFullYear();
    const m = String(now.getUTCMonth() + 1).padStart(2, "0");
    const d = String(now.getUTCDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  });
  const [selectedFlightId, setSelectedFlightId] = useState(null);
  const [selectedRouteKey, setSelectedRouteKey] = useState(null);
  const [selectedFlightsByRoute, setSelectedFlightsByRoute] = useState({});
  const [activeSegmentByRoute, setActiveSegmentByRoute] = useState({});
  const [selectedSeatNumber, setSelectedSeatNumber] = useState("");
  const [language, setLanguage] = useState("ES");
  const [actionLoading, setActionLoading] = useState(null);
  const [entryContext, setEntryContext] = useState(null);
  const [showEntryModal, setShowEntryModal] = useState(false);
  const [passengerForm, setPassengerForm] = useState({
    fullName: "",
    passportNumber: "",
    email: "",
  });

  const searchState = useSalesRoutePlanning();
  const seatState = useFlightSeatSelection(selectedFlightId);

  const selectedSeat = useMemo(() => {
    if (!seatState.availableSeats.length) return null;
    const byNumber = seatState.availableSeats.find((s) => s.seatNumber === selectedSeatNumber);
    return byNumber || seatState.availableSeats[0];
  }, [seatState.availableSeats, selectedSeatNumber]);

  const seatSummary = useMemo(() => {
    const seats = seatState.seats || [];
    const firstTotal = seats.filter((s) => s.seatClass === "FIRST").length;
    const ecoTotal = seats.filter((s) => s.seatClass === "ECONOMY").length;
    const firstAvailable = seats.filter((s) => s.seatClass === "FIRST" && s.seatState === "AVAILABLE").length;
    const ecoAvailable = seats.filter((s) => s.seatClass === "ECONOMY" && s.seatState === "AVAILABLE").length;
    return {
      total: seats.length,
      firstTotal,
      ecoTotal,
      firstAvailable,
      ecoAvailable,
    };
  }, [seatState.seats]);

  useEffect(() => {
    if (!seatState.availableSeats.length) {
      setSelectedSeatNumber("");
      return;
    }
    const exists = seatState.availableSeats.some((s) => s.seatNumber === selectedSeatNumber);
    if (!exists) {
      setSelectedSeatNumber(seatState.availableSeats[0].seatNumber);
    }
  }, [seatState.availableSeats, selectedSeatNumber]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(ENTRY_CONTEXT_STORAGE_KEY);
      if (!raw) {
        setShowEntryModal(true);
        return;
      }
      const parsed = JSON.parse(raw);
      if (!parsed?.entryCity || !parsed?.entryNodeId) {
        setShowEntryModal(true);
        return;
      }
      setEntryContext(parsed);
      setShowEntryModal(false);
    } catch {
      setShowEntryModal(true);
    }
  }, []);

  function persistEntryContext(option) {
    const value = {
      entryCity: option.entryCity,
      entryNodeId: option.entryNodeId,
    };
    localStorage.setItem(ENTRY_CONTEXT_STORAGE_KEY, JSON.stringify(value));
    setEntryContext(value);
    setShowEntryModal(false);
  }

  function resolveOperationErrorMessage(env) {
    const code = env?.errors?.[0]?.code;
    const raw = env?.errors?.[0]?.message || env?.message || "Error";

    if (code === "DISTRIBUTED_REPLICATION_FAILED" || String(raw).includes("replication has failures")) {
      return language === "ES"
        ? "No se pudo confirmar la reserva/compra en todos los nodos. Levanta NODE_2 y NODE_3 (puertos 8002 y 8003) o ejecuta start_all_nodes.py."
        : "Reservation/purchase could not be confirmed on all nodes. Start NODE_2 and NODE_3 (ports 8002 and 8003) or run start_all_nodes.py.";
    }

    if (code === "DISTRIBUTED_TIMEOUT") {
      return language === "ES"
        ? "La operacion distribuida expiro por timeout. Reintenta con los 3 nodos activos."
        : "Distributed operation timed out. Retry with all 3 nodes active.";
    }

    return raw;
  }

  async function handleSearch() {
    setSelectedFlightId(null);
    setSelectedRouteKey(null);
    setSelectedFlightsByRoute({});
    setActiveSegmentByRoute({});
    setSelectedSeatNumber("");
    await searchState.runSearch({ origin, destination, travelDate, limitPerSegment: 10 });
  }

  async function handleReserveSample() {
    if (!seatState.flight || !selectedSeat) return;
    if (!entryContext) {
      setShowEntryModal(true);
      return;
    }

    const fullName = String(passengerForm.fullName || "").trim();
    const passportNumber = String(passengerForm.passportNumber || "").trim().toUpperCase();
    const email = String(passengerForm.email || "").trim();

    if (!fullName || !passportNumber) {
      alert(language === "ES"
        ? "Completa nombre y pasaporte para reservar."
        : "Please complete full name and passport to reserve.");
      return;
    }

    if (email && !email.includes("@")) {
      alert(language === "ES"
        ? "Correo invalido."
        : "Invalid email.");
      return;
    }

    const payload = {
      flightId: seatState.flight.id,
      seatNumber: selectedSeat.seatNumber,
      passportNumber,
      fullName,
      email: email || null,
      entryCity: entryContext.entryCity,
      entryNodeId: entryContext.entryNodeId,
    };

    setActionLoading("reserve");
    try {
      const env = await seatState.reserve(payload);
      const backendMessage = resolveOperationErrorMessage(env);
      alert(env.success ? (language === "ES" ? `Reserva OK: ${env.data?.id}` : `Reservation OK: ${env.data?.id}`) : `Error: ${backendMessage}`);
    } finally {
      await seatState.refresh();
      setActionLoading(null);
    }
  }

  async function handlePurchaseSample() {
    if (!seatState.flight || !selectedSeat) return;
    if (!entryContext) {
      setShowEntryModal(true);
      return;
    }

    const fullName = String(passengerForm.fullName || "").trim();
    const passportNumber = String(passengerForm.passportNumber || "").trim().toUpperCase();
    const email = String(passengerForm.email || "").trim();

    if (!fullName || !passportNumber) {
      alert(language === "ES"
        ? "Completa nombre y pasaporte para comprar."
        : "Please complete full name and passport to purchase.");
      return;
    }

    if (email && !email.includes("@")) {
      alert(language === "ES"
        ? "Correo invalido."
        : "Invalid email.");
      return;
    }

    const payload = {
      flightId: seatState.flight.id,
      seatNumber: selectedSeat.seatNumber,
      passportNumber,
      fullName,
      email: email || null,
      entryCity: entryContext.entryCity,
      entryNodeId: entryContext.entryNodeId,
    };

    setActionLoading("purchase");
    try {
      const env = await seatState.purchase(payload);
      const backendMessage = resolveOperationErrorMessage(env);
      alert(env.success ? (language === "ES" ? `Compra OK: ${env.data?.ticketNumber || env.data?.id}` : `Purchase OK: ${env.data?.id}`) : `Error: ${backendMessage}`);
    } finally {
      await seatState.refresh();
      setActionLoading(null);
    }
  }

  function handleSelectSegmentFlight(routeKey, segIndex, flightId) {
    setSelectedRouteKey(routeKey);
    setActiveSegmentByRoute((prev) => ({
      ...prev,
      [routeKey]: segIndex,
    }));
    setSelectedFlightsByRoute((prev) => {
      const current = prev[routeKey] || {};
      return {
        ...prev,
        [routeKey]: {
          ...current,
          [segIndex]: flightId,
        },
      };
    });
    setSelectedFlightId(flightId);
  }

  function handleSelectConnectedItinerary(routeKey, route) {
    const selectedBySegment = {};
    for (let i = 0; i < route.segments.length; i += 1) {
      const firstFlight = route.segments[i]?.flights?.[0];
      if (firstFlight?.id) selectedBySegment[i] = firstFlight.id;
    }

    const firstSelectedSegment = route.segments.findIndex((seg, idx) => seg.flights.length > 0 && selectedBySegment[idx]);

    setSelectedRouteKey(routeKey);
    setSelectedFlightsByRoute((prev) => ({
      ...prev,
      [routeKey]: selectedBySegment,
    }));

    if (firstSelectedSegment >= 0) {
      setActiveSegmentByRoute((prev) => ({
        ...prev,
        [routeKey]: firstSelectedSegment,
      }));
      setSelectedFlightId(selectedBySegment[firstSelectedSegment]);
    }
  }

  return (
    <div style={{ fontFamily: "'Inter', system-ui, sans-serif", background: "#f8fafc", minHeight: "100vh" }}>
      <style>
        {`
          @keyframes heroFadeIn {
            0% { opacity: 0; transform: translateY(30px); filter: blur(5px); }
            100% { opacity: 1; transform: translateY(0); filter: blur(0); }
          }
          .hero-anim-1 { animation: heroFadeIn 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards; }
          .hero-anim-2 { animation: heroFadeIn 0.8s cubic-bezier(0.16, 1, 0.3, 1) 0.2s forwards; opacity: 0; }
          .hero-anim-3 { animation: heroFadeIn 0.8s cubic-bezier(0.16, 1, 0.3, 1) 0.4s forwards; opacity: 0; }
          
          .pabon-nav-link {
            position: relative;
            transition: color 0.3s ease;
            cursor: pointer;
          }
          .pabon-nav-link:hover {
            color: #0057a8 !important;
          }
          .pabon-nav-link:after {
            content: '';
            position: absolute;
            width: 100%;
            transform: scaleX(0);
            height: 2px;
            bottom: -6px;
            left: 0;
            background-color: #0057a8;
            transform-origin: bottom right;
            transition: transform 0.25s ease-out;
          }
          .pabon-nav-link:hover:after {
            transform: scaleX(1);
            transform-origin: bottom left;
          }
          .explore-btn {
            background: linear-gradient(135deg, #1e293b, #0f172a);
            color: #fff;
            border: none;
            border-radius: 12px;
            padding: 1rem 2rem;
            font-size: 0.95rem;
            font-weight: 700;
            letter-spacing: 1px;
            height: 54px;
            cursor: pointer;
            box-shadow: 0 10px 20px rgba(15,23,42,0.3);
            transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
          }
          .explore-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 15px 25px rgba(15,23,42,0.4);
            background: linear-gradient(135deg, #0f172a, #000);
          }
          .lang-btn {
            background: transparent;
            border: 1px solid #cbd5e1;
            border-radius: 20px;
            padding: 0.4rem 0.8rem;
            font-size: 0.8rem;
            font-weight: 700;
            cursor: pointer;
            color: #334155;
            transition: all 0.2s;
          }
          .lang-btn:hover {
            background: #e2e8f0;
          }
          .dash-btn {
            background: #002b5c;
            color: #fff;
            border: none;
            border-radius: 20px;
            padding: 0.5rem 1.2rem;
            font-size: 0.85rem;
            font-weight: 700;
            cursor: pointer;
            letter-spacing: 0.5px;
            transition: all 0.2s;
          }
          .dash-btn:hover {
            background: #0057a8;
            box-shadow: 0 4px 12px rgba(0, 87, 168, 0.3);
          }
          .dest-card {
            transition: transform 0.4s ease, box-shadow 0.4s ease;
            cursor: pointer;
            border-radius: 16px;
            overflow: hidden;
            background: #fff;
            box-shadow: 0 10px 25px rgba(0,0,0,0.06);
          }
          .dest-card:hover {
            transform: translateY(-8px);
            box-shadow: 0 20px 40px rgba(0,0,0,0.15);
          }
          .dest-card img {
            transition: transform 0.7s ease;
          }
          .dest-card:hover img {
            transform: scale(1.05);
          }
        `}
      </style>

      {/* Hero Section */}
      <div style={{
        backgroundImage: 'linear-gradient(rgba(15, 23, 42, 0.3), rgba(15, 23, 42, 0.5)), url("https://images.unsplash.com/photo-1436491865332-7a61a109cc05?q=80&w=2074&auto=format&fit=crop")',
        backgroundSize: "cover",
        backgroundPosition: "center",
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        overflow: "hidden"
      }}>
        {/* Header */}
        <header className="hero-anim-1" style={{
          display: "flex", justifyContent: "space-between", alignItems: "center", padding: "1.2rem 4rem",
          background: "rgba(255, 255, 255, 0.95)", backdropFilter: "blur(10px)",
          borderBottom: "1px solid rgba(255, 255, 255, 0.2)"
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: "800", fontSize: "1.2rem", color: "#0f172a", letterSpacing: "1px" }}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0057a8" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 2L11 13"/><path d="M22 2L15 22L11 13L2 9L22 2Z"/></svg>
            RAFAEL PABÓN
          </div>
          
          <nav style={{ display: "flex", gap: "2.5rem", fontWeight: "600", fontSize: "0.9rem", color: "#334155" }}>
            <span className="pabon-nav-link" style={{ color: "#0057a8" }}>{language === "ES" ? "Vuelos" : "Flights"}</span>
            <span className="pabon-nav-link">{language === "ES" ? "Destinos" : "Destinations"}</span>
          </nav>
          
          <div style={{ display: "flex", alignItems: "center", gap: "1.2rem" }}>
            {entryContext && (
              <button
                className="lang-btn"
                onClick={() => setShowEntryModal(true)}
                title={language === "ES" ? "Cambiar punto de conexión" : "Change connection entry"}
              >
                {entryContext.entryCity} ({entryContext.entryNodeId})
              </button>
            )}
            <button className="lang-btn" onClick={() => setLanguage(lang => lang === "ES" ? "EN" : "ES")}>
              {language === "ES" ? "EN" : "ES"}
            </button>
            <button className="dash-btn" onClick={() => window.location.href = "/dashboard"}>
              {language === "ES" ? "VER DASHBOARD" : "VIEW DASHBOARD"}
            </button>
          </div>
        </header>

        {/* Hero Body */}
        <main style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "2rem" }}>
          <div className="hero-anim-2" style={{ textAlign: "center" }}>
            <h1 style={{ fontSize: "4rem", color: "#fff", textShadow: "0 4px 15px rgba(0,0,0,0.5)", margin: "0 0 0.5rem 0", fontWeight: "400" }}>
              {language === "ES" ? "Elevando tu experiencia" : "Elevating your experience"}
            </h1>
            <p style={{ color: "#f8fafc", letterSpacing: "3px", fontSize: "0.95rem", fontWeight: "600", textShadow: "0 4px 15px rgba(0,0,0,0.8)", marginBottom: "3.5rem" }}>
              AEROLÍNEA RAFAEL PABÓN • ELITE SERVICE
            </p>
          </div>

          {/* Ticket Booking Widget */}
          <div className="hero-anim-3" style={{
            background: "rgba(255, 255, 255, 0.98)",
            backdropFilter: "blur(20px)",
            borderRadius: "24px",
            padding: "2rem 3rem",
            width: "100%",
            maxWidth: "1000px",
            boxShadow: "0 25px 60px rgba(0,0,0,0.3)"
          }}>
            <div style={{ display: "flex", gap: "1rem", marginBottom: "2rem" }}>
              <button style={{ background: "transparent", border: "none", color: "#475569", fontWeight: "700", fontSize: "0.80rem", cursor: "pointer", textTransform: "uppercase", letterSpacing: "1px" }}>{language === "ES" ? "Ida y Vuelta" : "Round Trip"}</button>
              <button style={{ background: "#0f172a", color: "#fff", border: "none", borderRadius: "20px", padding: "0.4rem 1.2rem", fontWeight: "700", fontSize: "0.80rem", cursor: "pointer", textTransform: "uppercase", letterSpacing: "1px", boxShadow: "0 4px 10px rgba(15,23,42,0.2)" }}>{language === "ES" ? "Solo Ida" : "One Way"}</button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr auto", gap: "1.2rem", alignItems: "end" }}>
              {/* ORIGIN */}
              <div>
                <label style={{ display: "block", fontSize: "0.75rem", fontWeight: "700", color: "#0057a8", marginBottom: "0.5rem", textTransform: "uppercase", letterSpacing: "1px" }}>{language === "ES" ? "Origen" : "Origin"}</label>
                <div style={{ position: "relative" }}>
                  <select 
                    value={origin} 
                    onChange={(e) => setOrigin(e.target.value)}
                    style={{ width: "100%", height: "54px", padding: "0 1rem 0 2.5rem", borderRadius: "12px", border: "1px solid #cbd5e1", fontSize: "1rem", color: "#0f172a", outline: "none", appearance: "none", background: "#f8fafc", cursor: "pointer" }}
                  >
                    {AIRPORT_CODES.map((code) => <option key={code} value={code}>{code}</option>)}
                  </select>
                  <svg style={{ position: "absolute", left: "12px", top: "50%", transform: "translateY(-50%)", color: "#475569" }} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17.8 19.2 16 11l-5-3-4 1v-2l10-4 6 12z"/></svg>
                </div>
              </div>

              {/* DESTINATION */}
              <div>
                <label style={{ display: "block", fontSize: "0.75rem", fontWeight: "700", color: "#0057a8", marginBottom: "0.5rem", textTransform: "uppercase", letterSpacing: "1px" }}>{language === "ES" ? "Destino" : "Destination"}</label>
                <div style={{ position: "relative" }}>
                  <select 
                    value={destination} 
                    onChange={(e) => setDestination(e.target.value)}
                    style={{ width: "100%", height: "54px", padding: "0 1rem 0 2.5rem", borderRadius: "12px", border: "1px solid #cbd5e1", fontSize: "1rem", color: "#0f172a", outline: "none", appearance: "none", background: "#f8fafc", cursor: "pointer" }}
                  >
                    {AIRPORT_CODES.map((code) => <option key={code} value={code}>{code}</option>)}
                  </select>
                  <svg style={{ position: "absolute", left: "12px", top: "50%", transform: "translateY(-50%)", color: "#475569" }} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17.8 19.2 16 11l-5-3-4 1v-2l10-4 6 12z"/></svg>
                </div>
              </div>

              {/* DATE BLOCK (visual placeholder) */}
              <div>
                <label style={{ display: "block", fontSize: "0.75rem", fontWeight: "700", color: "#0057a8", marginBottom: "0.5rem", textTransform: "uppercase", letterSpacing: "1px" }}>{language === "ES" ? "Salida" : "Departure"}</label>
                <div style={{ position: "relative" }}>
                  <input
                    type="date"
                    value={travelDate}
                    onChange={(e) => setTravelDate(e.target.value)}
                    style={{ width: "100%", height: "54px", padding: "0 1rem", borderRadius: "12px", border: "1px solid #cbd5e1", fontSize: "1rem", color: "#0f172a", outline: "none", background: "#f8fafc" }}
                  />
                </div>
              </div>

              <button onClick={handleSearch} className="explore-btn">
                {language === "ES" ? "EXPLORAR VUELOS" : "EXPLORE FLIGHTS"}
              </button>

            </div>
          </div>
        </main>
      </div>

      {/* Featured Destinations Section (Shown when not searching) */}
      {!selectedRouteKey && !searchState.loading && searchState.itineraries.length === 0 && (
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "5rem 2rem", animation: "heroFadeIn 0.8s ease forwards", animationDelay: "0.6s", opacity: 0 }}>
          <h2 style={{ fontSize: "2rem", color: "#0f172a", marginBottom: "0.5rem", fontWeight: "800", textAlign: "center" }}>
            {language === "ES" ? "Destinos" : "Destinations"}
          </h2>
          <p style={{ color: "#64748b", marginBottom: "3rem", fontSize: "1.1rem", textAlign: "center" }}>
            {language === "ES" ? "Planifica tu siguiente aventura con nuestras rutas directas." : "Plan your next adventure with our direct routes."}
          </p>
          
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: "2.5rem" }}>
            {DESTINATIONS_DATA.map((dest) => (
              <div 
                key={dest.id} 
                className="dest-card" 
                onClick={() => {
                  setDestination(dest.id);
                  if (AIRPORT_CODES.includes(dest.id)) {
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }
                }}
              >
                <div style={{ height: "220px", overflow: "hidden" }}>
                   <img src={dest.img} alt={dest.name} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                </div>
                <div style={{ padding: "1.8rem" }}>
                   <h4 style={{ margin: "0 0 0.5rem 0", fontSize: "1.4rem", color: "#002b5c", fontWeight: "800" }}>{dest.name}</h4>
                   <p style={{ margin: 0, color: "#475569", fontSize: "0.95rem", lineHeight: "1.5" }}>{dest.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Modern Search Results below the fold */}
      {selectedRouteKey || searchState.loading || searchState.error || searchState.itineraries.length > 0 ? (
        <div style={{ maxWidth: "1100px", margin: "0 auto", padding: "4rem 2rem" }}>
          
          {searchState.loading && (
            <div style={{ textAlign: "center", padding: "3rem", color: "#0057a8", fontWeight: "600", fontSize: "1.1rem" }}>
              {language === "ES" ? "Buscando las mejores opciones y rutas..." : "Searching for the best route options..."}
            </div>
          )}
          
          {searchState.error && (
            <div style={{ background: "#fee2e2", border: "1px solid #fca5a5", padding: "1.5rem", borderRadius: "8px", color: "#b91c1c", fontWeight: "500" }}>
              {searchState.error}
            </div>
          )}

          {searchState.itineraries.length > 0 && !searchState.loading && (
            <div>
              <h2 style={{ color: "#0f172a", fontSize: "1.8rem", marginBottom: "2rem", fontWeight: "700" }}>
                {language === "ES" ? "Opciones de Itinerarios" : "Available Itineraries"}
              </h2>
              
              <div style={{ display: "flex", flexDirection: "column", gap: "1.8rem" }}>
                {searchState.itineraries.map((route, routeIndex) => {
                  const routeKey = `${route.criterion}-${routeIndex}`;
                  const isRouteSelected = selectedRouteKey === routeKey;
                  const selectedBySegment = selectedFlightsByRoute[routeKey] || {};
                  const activeSegmentIndex = activeSegmentByRoute[routeKey] ?? 0;
                  const totalOperationalSegments = route.segments.filter((seg) => seg.flights.length > 0).length;
                  const selectedOperationalSegments = route.segments.filter((seg, idx) => seg.flights.length > 0 && selectedBySegment[idx]).length;
                  const itineraryReady = totalOperationalSegments > 0 && selectedOperationalSegments === totalOperationalSegments;

                  return (
                    <div key={routeKey} style={{ 
                      background: "#fff", 
                      borderRadius: "16px", 
                      border: isRouteSelected ? "2px solid #0057a8" : "1px solid #e2e8f0",
                      boxShadow: isRouteSelected ? "0 15px 35px rgba(0,87,168,0.12)" : "0 4px 10px rgba(0,0,0,0.03)",
                      overflow: "hidden",
                      transition: "all 0.3s ease"
                    }}>
                      {/* Standard Itinerary Header */}
                      <div style={{ background: isRouteSelected ? "#f0f6ff" : "#fff", padding: "1.5rem 2rem", borderBottom: "1px solid #e2e8f0", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "1.2rem" }}>
                          <span style={{ background: "#e0e7ff", color: "#3730a3", padding: "0.4rem 1rem", borderRadius: "20px", fontSize: "0.8rem", fontWeight: "700", textTransform: "uppercase" }}>
                            {route.criterion}
                          </span>
                          <span style={{ fontSize: "1rem", color: "#475569", fontWeight: "500" }}>
                            {language === "ES" ? "Duración" : "Duration"}: <strong>{route.totalTimeMinutes} min</strong>
                          </span>
                        </div>
                        <div style={{ display: "flex", gap: "2rem" }}>
                          <span style={{ color: "#0057a8", fontWeight: "800", fontSize: "1.2rem" }}>ECO: ${route.totalCost}</span>
                          <span style={{ color: "#d97706", fontWeight: "800", fontSize: "1.2rem" }}>FIRST: ${route.totalFirstClassCost}</span>
                        </div>
                        <button
                          onClick={() => handleSelectConnectedItinerary(routeKey, route)}
                          style={{
                            border: "1px solid #0057a8",
                            background: "#0057a8",
                            color: "#fff",
                            borderRadius: "999px",
                            padding: "0.45rem 0.9rem",
                            fontWeight: 700,
                            cursor: "pointer",
                          }}
                        >
                          {language === "ES" ? "Seleccionar itinerario conectado" : "Select connected itinerary"}
                        </button>
                      </div>

                      {!route.hasFlightsForAllSegments && (
                        <div style={{ background: "#fffbeb", color: "#b45309", padding: "1rem 2rem", fontSize: "0.9rem", borderBottom: "1px solid #fef3c7" }}>
                          ⚠️ {language === "ES" ? "Esta ruta óptima existe, pero algún tramo carece de vuelos operativos hoy." : "This optimal route exists, but some segments have no operative flights today."}
                        </div>
                      )}

                      <div style={{ padding: "1.5rem 2rem" }}>
                        {route.segments.length > 1 && (
                          <div
                            style={{
                              marginBottom: "1rem",
                              padding: "0.8rem 1rem",
                              borderRadius: "10px",
                              background: itineraryReady ? "#ecfdf5" : "#eff6ff",
                              border: itineraryReady ? "1px solid #86efac" : "1px solid #bfdbfe",
                            }}
                          >
                            <p style={{ margin: 0, fontSize: "0.9rem", color: "#1e293b", fontWeight: 600 }}>
                              {language === "ES"
                                ? `Itinerario conectado (${selectedOperationalSegments}/${totalOperationalSegments} tramos seleccionados)`
                                : `Connected itinerary (${selectedOperationalSegments}/${totalOperationalSegments} segments selected)`}
                            </p>
                          </div>
                        )}

                        {route.segments.map((segment, segIndex) => (
                          <div key={`${routeKey}-seg-${segIndex}`} style={{ marginBottom: segIndex === route.segments.length - 1 ? 0 : "2rem" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "1rem", marginBottom: "1rem" }}>
                              <div style={{ width: "36px", height: "36px", borderRadius: "50%", background: "#0f172a", color: "#fff", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: "600", fontSize: "1rem" }}>
                                {segIndex + 1}
                              </div>
                              <h4 style={{ margin: 0, color: "#1e293b", fontSize: "1.1rem" }}>
                                {segment.originAirportCode} <span style={{ color: "#cbd5e1" }}>➔</span> {segment.destinationAirportCode}
                              </h4>
                            </div>

                            <div style={{ paddingLeft: "3.5rem" }}>
                              {segment.flights.length === 0 ? (
                                <p style={{ margin: 0, color: "#ef4444", fontSize: "0.95rem", fontWeight: "500" }}>{language === "ES" ? "Sin vuelos en este tramo." : "No flights in this segment."}</p>
                              ) : (
                                <>
                                  <p style={{ margin: "0 0 0.6rem 0", color: "#64748b", fontSize: "0.86rem", fontWeight: 600 }}>
                                    {language === "ES"
                                      ? `Vuelos disponibles en este tramo: ${segment.flights.length}`
                                      : `Available flights for this segment: ${segment.flights.length}`}
                                  </p>
                                  <div style={{ display: "flex", flexWrap: "wrap", gap: "1rem" }}>
                                  {segment.flights.map((f) => {
                                    const isSelectedFlight = selectedBySegment[segIndex] === f.id;
                                    return (
                                      <button
                                        key={f.id}
                                        onClick={() => handleSelectSegmentFlight(routeKey, segIndex, f.id)}
                                        style={{
                                          border: isSelectedFlight ? "2px solid #0057a8" : "1px solid #cbd5e1",
                                          borderRadius: "12px",
                                          padding: "1rem 1.5rem",
                                          background: isSelectedFlight ? "#f0f9ff" : "#fff",
                                          cursor: "pointer",
                                          display: "flex",
                                          flexDirection: "column",
                                          alignItems: "flex-start",
                                          gap: "0.4rem",
                                          transition: "all 0.2s ease",
                                          minWidth: "180px",
                                          boxShadow: isSelectedFlight ? "0 4px 10px rgba(0,87,168,0.1)" : "none"
                                        }}
                                      >
                                        <span style={{ fontWeight: "800", color: isSelectedFlight ? "#0057a8" : "#334155", fontSize: "1.1rem" }}>{f.flightCode}</span>
                                        <span style={{ fontSize: "0.85rem", color: "#64748b", fontWeight: "500" }}>
                                          {new Date(f.scheduledDepartureUtcMs).toLocaleString(language === "ES" ? "es-ES" : "en-US", { dateStyle: "short", timeStyle: "short" })}
                                        </span>
                                      </button>
                                    );
                                  })}
                                </div>
                                </>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Flight Selection Action Box */}
                      {isRouteSelected && selectedFlightId && (
                        <div style={{ background: "#f8fafc", padding: "2rem", borderTop: "1px dashed #cbd5e1", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
                           <div style={{ flex: 1, minWidth: "250px" }}>
                             <h4 style={{ margin: "0 0 0.5rem 0", color: "#0f172a", fontSize: "1.1rem" }}>{language === "ES" ? "Tramo activo del itinerario" : "Active itinerary segment"}</h4>
                             {route.segments.length > 1 && (
                               <>
                               <p style={{ margin: "0 0 0.5rem 0", fontSize: "0.86rem", color: "#334155" }}>
                                 {language === "ES"
                                   ? "Una ruta con escala es un solo itinerario compuesto por varios vuelos conectados (uno por tramo)."
                                   : "A layover route is one itinerary composed of connected flights (one per segment)."}
                               </p>
                               <div style={{ display: "flex", gap: "0.6rem", alignItems: "center", flexWrap: "wrap", marginBottom: "0.65rem" }}>
                                 <label style={{ fontSize: "0.82rem", color: "#334155", fontWeight: 700 }}>
                                   {language === "ES" ? "Tramo activo" : "Active segment"}
                                 </label>
                                 <select
                                   value={String(activeSegmentIndex)}
                                   onChange={(e) => {
                                     const nextIdx = Number(e.target.value);
                                     const nextFlightId = selectedBySegment[nextIdx];
                                     setActiveSegmentByRoute((prev) => ({ ...prev, [routeKey]: nextIdx }));
                                     if (nextFlightId) setSelectedFlightId(nextFlightId);
                                   }}
                                   style={{ border: "1px solid #cbd5e1", borderRadius: "8px", padding: "0.35rem 0.55rem", background: "#fff" }}
                                 >
                                   {route.segments.map((seg, idx) => {
                                     const selectedFlight = seg.flights.find((f) => f.id === selectedBySegment[idx]);
                                     const selectedLabel = selectedFlight ? selectedFlight.flightCode : (language === "ES" ? "sin seleccionar" : "not selected");
                                     return (
                                       <option key={`${routeKey}-active-seg-${idx}`} value={String(idx)}>
                                         {`${idx + 1}. ${seg.originAirportCode}-${seg.destinationAirportCode} (${selectedLabel})`}
                                       </option>
                                     );
                                   })}
                                 </select>
                               </div>
                               {!itineraryReady && (
                                 <p style={{ margin: "0 0 0.45rem 0", fontSize: "0.82rem", color: "#92400e", fontWeight: 600 }}>
                                   {language === "ES"
                                     ? "Selecciona un vuelo en cada tramo para completar el itinerario conectado."
                                     : "Select one flight per segment to complete the connected itinerary."}
                                 </p>
                               )}
                               </>
                             )}
                             {seatState.loading && <p style={{ margin: 0, fontSize: "0.9rem", color: "#64748b" }}>{language === "ES" ? "Calculando capacidades..." : "Checking capacities..."}</p>}
                             {seatState.error && <p style={{ margin: 0, fontSize: "0.9rem", color: "#ef4444" }}>{seatState.error}</p>}
                             {seatState.flight && !seatState.loading && (
                               <div>
                                 <p style={{ margin: "0 0 0.35rem 0", fontSize: "0.92rem", color: "#334155", fontWeight: 600 }}>
                                   {language === "ES" ? "Datos del pasajero" : "Passenger details"}
                                 </p>
                                 <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: "0.5rem", marginBottom: "0.6rem", maxWidth: "560px" }}>
                                   <input
                                     type="text"
                                     placeholder={language === "ES" ? "Nombre completo" : "Full name"}
                                     value={passengerForm.fullName}
                                     onChange={(e) => setPassengerForm((prev) => ({ ...prev, fullName: e.target.value }))}
                                     style={{ border: "1px solid #cbd5e1", borderRadius: "8px", padding: "0.45rem 0.6rem", background: "#fff" }}
                                   />
                                   <input
                                     type="text"
                                     placeholder={language === "ES" ? "Pasaporte" : "Passport"}
                                     value={passengerForm.passportNumber}
                                     onChange={(e) => setPassengerForm((prev) => ({ ...prev, passportNumber: e.target.value }))}
                                     style={{ border: "1px solid #cbd5e1", borderRadius: "8px", padding: "0.45rem 0.6rem", background: "#fff" }}
                                   />
                                   <input
                                     type="email"
                                     placeholder={language === "ES" ? "Correo (opcional)" : "Email (optional)"}
                                     value={passengerForm.email}
                                     onChange={(e) => setPassengerForm((prev) => ({ ...prev, email: e.target.value }))}
                                     style={{ border: "1px solid #cbd5e1", borderRadius: "8px", padding: "0.45rem 0.6rem", background: "#fff" }}
                                   />
                                 </div>
                                 <p style={{ margin: "0 0 0.35rem 0", fontSize: "0.92rem", color: "#334155", fontWeight: 600 }}>
                                   {language === "ES" ? "Asientos reales del vuelo seleccionado" : "Real seats for selected flight"}
                                 </p>
                                 <p style={{ margin: "0 0 0.45rem 0", fontSize: "0.88rem", color: "#475569" }}>
                                   {language === "ES" ? "Total" : "Total"}: <strong>{seatSummary.total}</strong> |
                                   FIRST: <strong>{seatSummary.firstTotal}</strong> ({language === "ES" ? "disp." : "avail."} {seatSummary.firstAvailable}) |
                                   ECO: <strong>{seatSummary.ecoTotal}</strong> ({language === "ES" ? "disp." : "avail."} {seatSummary.ecoAvailable})
                                 </p>
                                 <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
                                   <label style={{ fontSize: "0.84rem", color: "#475569", fontWeight: 600 }}>
                                     {language === "ES" ? "Asiento a reservar/comprar" : "Seat to reserve/purchase"}
                                   </label>
                                   <select
                                     value={selectedSeatNumber}
                                     onChange={(e) => setSelectedSeatNumber(e.target.value)}
                                     style={{
                                       border: "1px solid #cbd5e1",
                                       borderRadius: "8px",
                                       padding: "0.45rem 0.6rem",
                                       fontWeight: 600,
                                       minWidth: "170px",
                                       background: "#fff",
                                     }}
                                   >
                                     {seatState.availableSeats.map((seat) => (
                                       <option key={seat.id} value={seat.seatNumber}>
                                         {seat.seatNumber} ({seat.seatClass})
                                       </option>
                                     ))}
                                   </select>
                                 </div>
                               </div>
                             )}
                           </div>
                           <div style={{ display: "flex", gap: "1.2rem", flexWrap: "wrap" }}>
                             <button 
                               onClick={handleReserveSample} 
                               disabled={!selectedSeat || actionLoading !== null || seatState.loading}
                               style={{
                                 background: "transparent",
                                 border: "2px solid #0057a8",
                                 color: "#0057a8",
                                 padding: "0.8rem 1.8rem",
                                 borderRadius: "12px",
                                 fontWeight: "700",
                                 fontSize: "0.95rem",
                                 cursor: selectedSeat && actionLoading === null && !seatState.loading ? "pointer" : "not-allowed",
                                 opacity: selectedSeat && actionLoading === null && !seatState.loading ? 1 : 0.5,
                                 transition: "all 0.2s"
                               }}
                             >
                               {actionLoading === "reserve"
                                 ? (language === "ES" ? "Reservando..." : "Reserving...")
                                 : (language === "ES" ? "Reservar" : "Reserve")}
                             </button>
                             <button 
                               onClick={handlePurchaseSample} 
                               disabled={!selectedSeat || actionLoading !== null || seatState.loading}
                               style={{
                                 background: "#f6b81a",
                                 border: "none",
                                 color: "#002b5c",
                                 padding: "0.8rem 1.8rem",
                                 borderRadius: "12px",
                                 fontWeight: "800",
                                 fontSize: "0.95rem",
                                 cursor: selectedSeat && actionLoading === null && !seatState.loading ? "pointer" : "not-allowed",
                                 opacity: selectedSeat && actionLoading === null && !seatState.loading ? 1 : 0.5,
                                 transition: "all 0.2s",
                                 boxShadow: "0 4px 15px rgba(246, 184, 26, 0.3)"
                               }}
                             >
                               {actionLoading === "purchase"
                                 ? (language === "ES" ? "Comprando..." : "Purchasing...")
                                 : (language === "ES" ? "Comprar Boleto" : "Buy Ticket")}
                             </button>
                           </div>
                        </div>
                      )}

                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      ) : null}

      {showEntryModal && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 300,
            background: "rgba(15, 23, 42, 0.55)",
            display: "grid",
            placeItems: "center",
            padding: "1rem",
          }}
        >
          <div
            style={{
              width: "min(720px, 96vw)",
              background: "#ffffff",
              borderRadius: "16px",
              padding: "1.4rem",
              boxShadow: "0 30px 80px rgba(2, 6, 23, 0.35)",
            }}
          >
            <h3 style={{ margin: "0 0 0.35rem 0", color: "#0f172a" }}>
              {language === "ES" ? "¿Desde dónde te conectas?" : "Where are you connecting from?"}
            </h3>
            <p style={{ margin: "0 0 1rem 0", color: "#475569", fontSize: "0.9rem" }}>
              {language === "ES"
                ? "Esto se guarda como entryCity/entryNodeId para métricas de compra y reserva en el dashboard."
                : "This is stored as entryCity/entryNodeId for purchase and reservation metrics in the dashboard."}
            </p>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "0.75rem" }}>
              {ENTRY_CONTEXT_OPTIONS.map((option) => (
                <button
                  key={option.entryNodeId}
                  type="button"
                  onClick={() => persistEntryContext(option)}
                  style={{
                    textAlign: "left",
                    border: "1px solid #cbd5e1",
                    background: "#f8fafc",
                    borderRadius: "12px",
                    padding: "0.9rem",
                    cursor: "pointer",
                  }}
                >
                  <div style={{ fontWeight: 700, color: "#0f172a" }}>
                    {language === "ES" ? option.titleEs : option.titleEn}
                  </div>
                  <div style={{ fontSize: "0.82rem", color: "#334155", marginTop: "0.2rem" }}>{option.entryCity}</div>
                  <div style={{ fontSize: "0.78rem", color: "#64748b", marginTop: "0.2rem" }}>{option.subtitle}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

