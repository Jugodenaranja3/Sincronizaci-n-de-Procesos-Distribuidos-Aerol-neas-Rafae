import { useState } from "react";
import { apiCancelReservation, apiCancelTicket } from "../../shared/api.js";
import { updateTicketStatus } from "../../shared/walletStorage.js";
import { t } from "../../shared/i18n.js";

export default function CancellationPanel({ ticket, reservationId, type = "ticket", onCancel, locale = "ES" }) {
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleCancel = async () => {
    setIsLoading(true);
    setMessage("");
    setError("");

    try {
      let response;
      if (type === "reservation") {
        response = await apiCancelReservation(reservationId);
      } else {
        response = await apiCancelTicket(ticket?.id);
        if (response.success) {
          updateTicketStatus(ticket.id, "CANCELLED");
        }
      }

      if (response.success) {
        setMessage(
          type === "reservation" 
            ? t("msg.reservation_cancelled", locale)
            : t("msg.purchase_cancelled", locale)
        );
        onCancel?.();
      } else {
        setError(response.errors?.[0]?.message || t("msg.error", locale));
      }
    } catch (e) {
      setError(e.message || t("msg.error", locale));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div style={{
      border: "1px solid #ff9800",
      borderRadius: "4px",
      padding: "1rem",
      marginTop: "1rem",
      backgroundColor: "#fff3e0"
    }}>
      <h4 style={{ marginTop: 0, color: "#ff9800" }}>
        {type === "reservation" ? t("booking.cancel_reservation", locale) : t("booking.cancel_purchase", locale)}
      </h4>
      
      <p style={{ fontSize: "0.9rem", color: "#666", marginBottom: "1rem" }}>
        {type === "reservation"
          ? "¿Estás seguro de que deseas cancelar esta reserva? Esta acción no se puede deshacer."
          : "¿Estás seguro de que deseas cancelar esta compra? Esta acción no se puede deshacer."
        }
      </p>

      {error && (
        <div style={{
          backgroundColor: "#ffebee",
          border: "1px solid #c62828",
          color: "#c62828",
          padding: "0.75rem",
          borderRadius: "4px",
          marginBottom: "1rem",
          fontSize: "0.9rem"
        }}>
          ❌ {error}
        </div>
      )}

      {message && (
        <div style={{
          backgroundColor: "#e8f5e9",
          border: "1px solid #2e7d32",
          color: "#2e7d32",
          padding: "0.75rem",
          borderRadius: "4px",
          marginBottom: "1rem",
          fontSize: "0.9rem"
        }}>
          ✅ {message}
        </div>
      )}

      <button
        type="button"
        onClick={handleCancel}
        disabled={isLoading}
        style={{
          backgroundColor: "#ff9800",
          color: "white",
          border: "none",
          padding: "0.5rem 1rem",
          borderRadius: "4px",
          cursor: isLoading ? "not-allowed" : "pointer",
          opacity: isLoading ? 0.6 : 1,
          fontWeight: "600"
        }}
      >
        {isLoading ? t("msg.loading", locale) : t("booking.cancel_purchase", locale)}
      </button>
    </div>
  );
}
