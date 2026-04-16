/**
 * Wallet/Billetera storage: manage user tickets and bookings.
 * 
 * Ticket structure:
 * - id: unique ticket ID
 * - ticketNumber: ticket number
 * - flightCode: flight code
 * - route: route (e.g., "BOG → MDE")
 * - departureDate: departure date UTC ms
 * - passengerName: passenger name
 * - passengerPassport: passport number
 * - seatNumber: seat number
 * - seatClass: seat class (ECONOMY/FIRST)
 * - status: status (ACTIVE/CANCELLED/USED)
 * - purchaseDate: purchase date UTC ms
 * - price: price paid
 * - pdfUrl: optional PDF URL
 */

const WALLET_KEY = "ARP_USER_WALLET";

export function getWallet() {
  try {
    return JSON.parse(localStorage.getItem(WALLET_KEY) || "[]");
  } catch (e) {
    console.error("Error reading wallet:", e);
    return [];
  }
}

export function addTicketToWallet(ticket) {
  try {
    const wallet = getWallet();
    if (!ticket.id) {
      if (ticket.ticketId) {
        ticket.id = ticket.ticketId;
      } else {
        ticket.id = `ticket-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
      }
    }
    wallet.push(ticket);
    localStorage.setItem(WALLET_KEY, JSON.stringify(wallet));
    return ticket.id;
  } catch (e) {
    console.error("Error adding ticket to wallet:", e);
    return null;
  }
}

export function updateTicketStatus(ticketId, status) {
  try {
    const wallet = getWallet();
    const ticket = wallet.find(t => t.id === ticketId);
    if (ticket) {
      ticket.status = status;
      localStorage.setItem(WALLET_KEY, JSON.stringify(wallet));
    }
    return ticket;
  } catch (e) {
    console.error("Error updating ticket status:", e);
    return null;
  }
}

export function cancelTicket(ticketId) {
  return updateTicketStatus(ticketId, "CANCELLED");
}

export function getTicket(ticketId) {
  const wallet = getWallet();
  return wallet.find(t => t.id === ticketId);
}

export function deleteTicket(ticketId) {
  try {
    const wallet = getWallet();
    const filtered = wallet.filter(t => t.id !== ticketId);
    localStorage.setItem(WALLET_KEY, JSON.stringify(filtered));
  } catch (e) {
    console.error("Error deleting ticket:", e);
  }
}

export function clearWallet() {
  try {
    localStorage.removeItem(WALLET_KEY);
  } catch (e) {
    console.error("Error clearing wallet:", e);
  }
}
