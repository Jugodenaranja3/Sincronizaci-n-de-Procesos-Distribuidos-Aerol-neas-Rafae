import { createBrowserRouter } from "react-router-dom";
import FlightSearch from "./sales_ux/ui/FlightSearch.jsx";

export const router = createBrowserRouter([
  { path: "/", element: <FlightSearch /> },
  { path: "/sales", element: <FlightSearch /> },
]);

