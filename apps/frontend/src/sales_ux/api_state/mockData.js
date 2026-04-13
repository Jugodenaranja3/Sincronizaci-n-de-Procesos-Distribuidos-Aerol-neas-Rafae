// Mock data for flights
export const mockFlights = [
  {
    id: 1,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP101",
    origin: "Bogotá (BOG)",
    destination: "Medellín (MDE)",
    departureTime: "08:00",
    arrivalTime: "09:30",
    duration: "1h 30m",
    price: 150000,
    class: "Económica",
    seatsAvailable: 45,
    totalSeats: 60
  },
  {
    id: 2,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP102",
    origin: "Bogotá (BOG)",
    destination: "Cali (CLO)",
    departureTime: "10:00",
    arrivalTime: "11:45",
    duration: "1h 45m",
    price: 180000,
    class: "Económica",
    seatsAvailable: 30,
    totalSeats: 60
  },
  {
    id: 3,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP201",
    origin: "Medellín (MDE)",
    destination: "Bogotá (BOG)",
    departureTime: "14:00",
    arrivalTime: "15:30",
    duration: "1h 30m",
    price: 160000,
    class: "Primera Clase",
    seatsAvailable: 12,
    totalSeats: 30
  },
  // Add more as needed
];

export const mockAirports = [
  { code: "BOG", name: "Bogotá", fullName: "Bogotá (BOG)" },
  { code: "MDE", name: "Medellín", fullName: "Medellín (MDE)" },
  { code: "CLO", name: "Cali", fullName: "Cali (CLO)" },
  { code: "BAQ", name: "Barranquilla", fullName: "Barranquilla (BAQ)" },
  { code: "CTG", name: "Cartagena", fullName: "Cartagena (CTG)" },
];

// Function to generate seats for a flight
export function generateSeats(flightId, totalSeats) {
  const rows = Math.ceil(totalSeats / 6); // 6 seats per row: A B C D E F
  const seats = [];
  for (let row = 1; row <= rows; row++) {
    ['A', 'B', 'C', 'D', 'E', 'F'].forEach(seat => {
      if (seats.length < totalSeats) {
        seats.push({
          id: `${row}${seat}`,
          row,
          seat,
          seatClass: row <= 2 ? 'Primera Clase' : 'Económica',
          status: 'available', // available, reserved, purchased
          name: '',
          nit: ''
        });
      }
    });
  }
  return seats;
}

// Load seats from localStorage
export function loadSeats(flightId) {
  const stored = localStorage.getItem(`seats_${flightId}`);
  if (stored) {
    return JSON.parse(stored).map((seat) => ({
      ...seat,
      seatClass: seat.seatClass || (seat.row <= 2 ? 'Primera Clase' : 'Económica')
    }));
  }
  const flight = mockFlights.find(f => f.id === flightId);
  return generateSeats(flightId, flight.totalSeats);
}

// Save seats to localStorage
export function saveSeats(flightId, seats) {
  localStorage.setItem(`seats_${flightId}`, JSON.stringify(seats));
}