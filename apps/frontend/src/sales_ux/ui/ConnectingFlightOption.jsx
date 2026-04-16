import React from 'react';
import { t } from '../../shared/i18n';

export default function ConnectingFlightOption({ flight, connection, locale, onSelect }) {
  const departureTime = new Date(flight.scheduledDepartureUtcMs).toLocaleTimeString(
    locale === 'en' ? 'en-US' : 'es-ES',
    { hour: '2-digit', minute: '2-digit' }
  );

  const economyPrice = connection.economyPrice;
  const firstClassPrice = connection.firstClassPrice;
  const isDirect = connection.type === 'direct';

  const cardStyle = {
    border: isDirect ? '2px solid #dcdcdc' : '2px solid #FF9800',
    borderRadius: '8px',
    padding: '1rem',
    marginBottom: '1rem',
    backgroundColor: isDirect ? '#ffffff' : '#FFF8F0',
    cursor: 'pointer',
    transition: 'all 0.2s ease',
  };

  const hoverStyle = {
    backgroundColor: isDirect ? '#f7f7f7' : '#FFE0CC',
    boxShadow: isDirect ? '0 4px 12px rgba(0, 0, 0, 0.08)' : '0 4px 12px rgba(255, 152, 0, 0.3)',
  };

  const iconColor = isDirect ? '#7f8c8d' : '#FF9800';
  const detailBorder = isDirect ? '1px solid #e0e0e0' : '1px solid #FFD47F';
  const detailText = isDirect
    ? 'Vuelo directo • Precio total para un solo trayecto'
    : `Conexión a través de ${connection.intermediate} • Precio total incluye ambos segmentos`;

  return (
    <div
      onClick={onSelect}
      style={cardStyle}
      onMouseEnter={(e) => {
        e.currentTarget.style.backgroundColor = hoverStyle.backgroundColor;
        e.currentTarget.style.boxShadow = hoverStyle.boxShadow;
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.backgroundColor = cardStyle.backgroundColor;
        e.currentTarget.style.boxShadow = 'none';
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ flex: 1 }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '1rem',
              marginBottom: '0.5rem',
              fontSize: '1.1rem',
              fontWeight: '700',
              color: '#2c3e50'
            }}
          >
            <span>{flight.originAirportCode}</span>
            <span style={{ color: iconColor }}>✈️</span>
            {isDirect ? (
              <span>{flight.destinationAirportCode}</span>
            ) : (
              <>
                <span style={{ fontSize: '0.85rem', color: '#7f8c8d', fontWeight: '600' }}>
                  {connection.intermediate}
                </span>
                <span style={{ color: iconColor }}>✈️</span>
                <span>{flight.destinationAirportCode}</span>
              </>
            )}
          </div>

          <div style={{ display: 'flex', gap: '2rem', fontSize: '0.9rem', color: '#555', flexWrap: 'wrap' }}>
            <div>
              <strong>{t('results.flight_code', locale)}:</strong> {flight.flightCode}
            </div>
            <div>
              <strong>{t('results.status', locale)}:</strong>
              <span style={{ color: '#27ae60', fontWeight: '600' }}>
                {' '}✓ Disponible
              </span>
            </div>
            <div>
              <strong>{t('results.departure', locale)}:</strong> {departureTime}
            </div>
            <div>
              <strong>{isDirect ? 'Tipo' : 'Paradas'}:</strong>{' '}
              {isDirect ? 'Directo' : `1 escala en ${connection.intermediate}`}
            </div>
          </div>
        </div>

        <div
          style={{
            textAlign: 'right',
            marginLeft: '2rem',
            borderLeft: `2px solid ${isDirect ? '#dcdcdc' : '#FF9800'}`,
            paddingLeft: '1rem'
          }}
        >
          <div style={{ fontSize: '0.85rem', color: '#7f8c8d', marginBottom: '0.5rem' }}>
            Económica
          </div>
          <div style={{ fontSize: '1.3rem', fontWeight: '700', color: '#2c3e50', marginBottom: '0.5rem' }}>
            ${economyPrice ?? 'N/A'}
          </div>
          <div style={{ fontSize: '0.85rem', color: '#7f8c8d', marginBottom: '0.5rem' }}>
            Primera Clase
          </div>
          <div style={{ fontSize: '1.3rem', fontWeight: '700', color: isDirect ? '#2c3e50' : '#FF9800' }}>
            ${firstClassPrice ?? 'N/A'}
          </div>
        </div>
      </div>

      <div
        style={{
          marginTop: '0.75rem',
          paddingTop: '0.75rem',
          borderTop: detailBorder,
          fontSize: '0.85rem',
          color: '#7f8c8d'
        }}
      >
        {detailText}
      </div>
    </div>
  );
}
