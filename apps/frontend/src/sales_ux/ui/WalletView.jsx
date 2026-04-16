import { useState, useEffect } from "react";
import { getWallet } from "../../shared/walletStorage.js";
import { t } from "../../shared/i18n.js";
import TicketCard from "./TicketCard.jsx";

export default function WalletView({ locale = "ES" }) {
  const [wallet, setWallet] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadWallet = () => {
      const tickets = getWallet();
      setWallet(tickets || []);
      setLoading(false);
    };
    loadWallet();
  }, []);

  const handleTicketCancelled = () => {
    // Reload wallet after cancellation
    setWallet(getWallet());
  };

  if (loading) {
    return <div>{t("msg.loading", locale)}</div>;
  }

  return (
    <div className="page-wrapper" style={{ padding: "2rem" }}>
      <h1>{t("ticket.wallet", locale)}</h1>
      
      {wallet.length === 0 ? (
        <div style={{
          textAlign: "center",
          padding: "2rem",
          backgroundColor: "#f5f5f5",
          borderRadius: "4px",
          marginTop: "1rem"
        }}>
          <p>{t("msg.no_results", locale)}</p>
        </div>
      ) : (
        <div>
          {wallet.map((ticket) => (
            <TicketCard
              key={ticket.id}
              ticket={ticket}
              locale={locale}
              onCancelled={handleTicketCancelled}
            />
          ))}
        </div>
      )}
    </div>
  );
}
