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
    totalSeats: 60,
    hasScale: false,
    scales: []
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
    totalSeats: 60,
    hasScale: false,
    scales: []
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
    totalSeats: 30,
    hasScale: false,
    scales: []
  },
  {
    id: 4,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP301",
    origin: "Bogotá (BOG)",
    destination: "Cartagena (CTG)",
    departureTime: "06:00",
    arrivalTime: "09:30",
    duration: "3h 30m",
    price: 250000,
    class: "Económica",
    seatsAvailable: 35,
    totalSeats: 50,
    hasScale: true,
    scales: [
      {
        airport: "Medellín (MDE)",
        arrivalTime: "07:00",
        departureTime: "08:30",
        duration: "1h 30m"
      }
    ]
  },
  {
    id: 5,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP302",
    origin: "Cartagena (CTG)",
    destination: "Bogotá (BOG)",
    departureTime: "16:00",
    arrivalTime: "17:30",
    duration: "1h 30m",
    price: 210000,
    class: "Primera Clase",
    seatsAvailable: 8,
    totalSeats: 25,
    hasScale: false,
    scales: []
  },
  {
    id: 6,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP401",
    origin: "Bogotá (BOG)",
    destination: "Barranquilla (BAQ)",
    departureTime: "09:00",
    arrivalTime: "13:15",
    duration: "4h 15m",
    price: 320000,
    class: "Económica",
    seatsAvailable: 28,
    totalSeats: 45,
    hasScale: true,
    scales: [
      {
        airport: "Medellín (MDE)",
        arrivalTime: "10:00",
        departureTime: "11:30",
        duration: "1h 30m"
      },
      {
        airport: "Cartagena (CTG)",
        arrivalTime: "12:30",
        departureTime: "13:45",
        duration: "1h 15m"
      }
    ]
  },
  {
    id: 7,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP501",
    origin: "Medellín (MDE)",
    destination: "Cartagena (CTG)",
    departureTime: "11:00",
    arrivalTime: "14:30",
    duration: "3h 30m",
    price: 280000,
    class: "Económica",
    seatsAvailable: 20,
    totalSeats: 40,
    hasScale: true,
    scales: [
      {
        airport: "Bogotá (BOG)",
        arrivalTime: "12:00",
        departureTime: "13:30",
        duration: "1h 30m"
      }
    ]
  },
  {
    id: 8,
    airline: "Aerolíneas Rafael Pabón",
    flightNumber: "ARP601",
    origin: "Cali (CLO)",
    destination: "Cartagena (CTG)",
    departureTime: "07:30",
    arrivalTime: "11:45",
    duration: "4h 15m",
    price: 350000,
    class: "Primera Clase",
    seatsAvailable: 10,
    totalSeats: 20,
    hasScale: true,
    scales: [
      {
        airport: "Bogotá (BOG)",
        arrivalTime: "08:30",
        departureTime: "09:45",
        duration: "1h 15m"
      },
      {
        airport: "Medellín (MDE)",
        arrivalTime: "10:45",
        departureTime: "11:30",
        duration: "45m"
      }
    ]
  }
];

export const mockAirports = [
  { code: "BOG", name: "Bogotá", fullName: "Bogotá (BOG)" },
  { code: "MDE", name: "Medellín", fullName: "Medellín (MDE)" },
  { code: "CLO", name: "Cali", fullName: "Cali (CLO)" },
  { code: "BAQ", name: "Barranquilla", fullName: "Barranquilla (BAQ)" },
  { code: "CTG", name: "Cartagena", fullName: "Cartagena (CTG)" },
];

// Lista de países organizados por continentes
export const countriesByContinent = {
  América: [
    { code: "AR", name: "Argentina", flag: "🇦🇷", node: "NODE_1" },
    { code: "BO", name: "Bolivia", flag: "🇧🇴", node: "NODE_1" },
    { code: "BR", name: "Brasil", flag: "🇧🇷", node: "NODE_1" },
    { code: "CA", name: "Canadá", flag: "🇨🇦", node: "NODE_1" },
    { code: "CL", name: "Chile", flag: "🇨🇱", node: "NODE_1" },
    { code: "CO", name: "Colombia", flag: "🇨🇴", node: "NODE_1" },
    { code: "MX", name: "México", flag: "🇲🇽", node: "NODE_1" },
    { code: "PE", name: "Perú", flag: "🇵🇪", node: "NODE_1" },
    { code: "US", name: "Estados Unidos", flag: "🇺🇸", node: "NODE_1" },
    { code: "UY", name: "Uruguay", flag: "🇺🇾", node: "NODE_1" },
    { code: "VE", name: "Venezuela", flag: "🇻🇪", node: "NODE_1" },
  ],
  Europa: [
    { code: "DE", name: "Alemania", flag: "🇩🇪", node: "NODE_2" },
    { code: "ES", name: "España", flag: "🇪🇸", node: "NODE_2" },
    { code: "FR", name: "Francia", flag: "🇫🇷", node: "NODE_2" },
    { code: "GB", name: "Reino Unido", flag: "🇬🇧", node: "NODE_2" },
    { code: "IT", name: "Italia", flag: "🇮🇹", node: "NODE_2" },
    { code: "PT", name: "Portugal", flag: "🇵🇹", node: "NODE_2" },
    { code: "RU", name: "Rusia", flag: "🇷🇺", node: "NODE_2" },
  ],
  Asia: [
    { code: "CN", name: "China", flag: "🇨🇳", node: "NODE_2" },
    { code: "IN", name: "India", flag: "🇮🇳", node: "NODE_2" },
    { code: "JP", name: "Japón", flag: "🇯🇵", node: "NODE_2" },
    { code: "KR", name: "Corea del Sur", flag: "🇰🇷", node: "NODE_2" },
  ],
  África: [
    { code: "ZA", name: "Sudáfrica", flag: "🇿🇦", node: "NODE_1" },
  ],
  Oceanía: [
    // No hay países específicos en la lista, pero se puede agregar si es necesario
  ],
};

// Para compatibilidad, mantener una lista plana
export const countries = Object.values(countriesByContinent).flat();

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