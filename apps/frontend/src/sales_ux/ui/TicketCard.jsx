import React, { useState } from 'react';
import { t } from '../../shared/i18n';
import { apiCancelTicket, apiGeneratePDF } from '../../shared/api';
import { cancelTicket } from '../../shared/walletStorage';
import '../styles/TicketCard.css';

export default function TicketCard({ ticket, locale, onCancelled }) {
  const [isLoading, setIsLoading] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  if (!ticket) return null;

  // Format date for display
  const formatDate = (utcMs) => {
    if (!utcMs) return 'N/A';
    const date = new Date(utcMs);
    return date.toLocaleDateString(locale === 'en' ? 'en-US' : 'es-ES', {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const backendTicketId = ticket.ticketId || ticket.id;

  // Handle ticket cancellation
  const handleCancelTicket = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await apiCancelTicket(backendTicketId);
      if (response.success) {
        // Update local storage
        cancelTicket(ticket.id || backendTicketId);
        setSuccess(true);
        setShowConfirm(false);
        if (onCancelled) {
          onCancelled();
        }
      } else {
        setError(response.message || 'Error cancelling ticket');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  // Handle PDF download
  const formatDisplayError = (error) => {
    if (!error) return 'Error descargando el PDF';
    if (typeof error === 'string') return error;
    if (typeof error.message === 'string') return error.message;
    if (error.message) return JSON.stringify(error.message);
    return JSON.stringify(error);
  };

  const handleDownloadPDF = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await apiGeneratePDF(backendTicketId);
      if (response.success) {
        setSuccess(true);
        setTimeout(() => setSuccess(false), 3000);
      } else {
        setError(formatDisplayError(response.errors?.[0] || response.message));
      }
    } catch (err) {
      setError(formatDisplayError(err || 'Error descargando el PDF'));
    } finally {
      setIsLoading(false);
    }
  };

  const isCancelled = ticket.ticketStatus === 'CANCELLED';
  const isPaid = ticket.ticketStatus === 'PAID';

  return (
    <div className={`ticket-card ${isCancelled ? 'cancelled' : ''}`}>
      <div className="ticket-header">
        <div className="airline-name">✈️ {t('label.airline', locale)}</div>
        <div className="ticket-number">
          <span className="label">{t('label.ticketNumber', locale)}:</span>
          <span className="value">{ticket.ticketNumber}</span>
        </div>
      </div>

      <div className="ticket-sep" />

      <div className="ticket-body">
        {/* Passenger Info Section */}
        <div className="ticket-section">
          <div className="section-title">{t('label.passenger', locale)}</div>
          <div className="section-content">
            <div className="info-row">
              <span className="label">{t('label.name', locale)}:</span>
              <span className="value">{ticket.fullName || 'N/A'}</span>
            </div>
            <div className="info-row">
              <span className="label">{t('label.email', locale)}:</span>
              <span className="value email">{ticket.email || 'N/A'}</span>
            </div>
            <div className="info-row">
              <span className="label">{t('label.passport', locale)}:</span>
              <span className="value">{ticket.passportNumber || 'N/A'}</span>
            </div>
          </div>
        </div>

        <div className="ticket-sep-small" />

        {/* Flight Info Section */}
        <div className="ticket-section">
          <div className="section-title">{t('label.flight', locale)}</div>
          <div className="section-content">
            <div className="flight-route">
              <div className="airport">
                <div className="code">{ticket.originAirportCode}</div>
                <div className="label">{t('label.departure', locale)}</div>
              </div>
              <div className="arrow">→</div>
              <div className="airport">
                <div className="code">{ticket.destinationAirportCode}</div>
                <div className="label">{t('label.arrival', locale)}</div>
              </div>
            </div>
            <div className="info-row">
              <span className="label">{t('label.flightCode', locale)}:</span>
              <span className="value">{ticket.flightCode}</span>
            </div>
            <div className="info-row">
              <span className="label">{t('label.departure', locale)}:</span>
              <span className="value">{formatDate(ticket.scheduledDepartureUtcMs)}</span>
            </div>
          </div>
        </div>

        <div className="ticket-sep-small" />

        {/* Seat & Price Section */}
        <div className="ticket-section">
          <div className="section-title">{t('label.bookingDetails', locale)}</div>
          <div className="section-content">
            <div className="seat-price-container">
              <div className="seat-info">
                <div className="label">{t('label.seat', locale)}</div>
                <div className="seat-number">{ticket.seatNumber}</div>
              </div>
              <div className="seat-sep" />
              <div className="price-info">
                <div className="label">{t('label.fare', locale)}</div>
                <div className="price">${ticket.pricePaid}</div>
              </div>
            </div>
            <div className="info-row">
              <span className="label">{t('label.status', locale)}:</span>
              <span className={`status-badge status-${ticket.ticketStatus}`}>
                {ticket.ticketStatus}
              </span>
            </div>
          </div>
        </div>

        <div className="ticket-sep-small" />

        {/* Issued Date Section */}
        <div className="ticket-section">
          <div className="info-row">
            <span className="label">{t('label.issuedAt', locale)}:</span>
            <span className="value">{formatDate(ticket.issuedAtUtcMs)}</span>
          </div>
        </div>
      </div>

      {/* Actions */}
      {isPaid && (
        <div className="ticket-actions">
          <button
            onClick={() => handleDownloadPDF()}
            disabled={isLoading}
            className="btn-download"
            title="Download ticket as PDF"
          >
            📥 {t('btn.downloadPDF', locale)}
          </button>
          <button
            onClick={() => setShowConfirm(true)}
            disabled={isLoading}
            className="btn-cancel"
            title="Cancel this ticket"
          >
            ✕ {t('btn.cancel', locale)}
          </button>
        </div>
      )}

      {/* Status Messages */}
      {success && (
        <div className="ticket-success">
          ✓ {t('msg.success', locale)}
        </div>
      )}

      {error && (
        <div className="ticket-error">
          ✕ {error}
        </div>
      )}

      {/* Confirmation Modal */}
      {showConfirm && (
        <div className="ticket-modal-overlay">
          <div className="ticket-modal">
            <h3>{t('confirm.cancelTicket', locale)}</h3>
            <p>{t('msg.cancelTicketConfirm', locale)}</p>
            <div className="modal-buttons">
              <button
                onClick={() => setShowConfirm(false)}
                disabled={isLoading}
                className="btn-secondary"
              >
                {t('btn.cancel', locale)}
              </button>
              <button
                onClick={handleCancelTicket}
                disabled={isLoading}
                className="btn-danger"
              >
                {isLoading ? `⏳ ${t('msg.processing', locale)}` : `✓ ${t('confirm.yes', locale)}`}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
