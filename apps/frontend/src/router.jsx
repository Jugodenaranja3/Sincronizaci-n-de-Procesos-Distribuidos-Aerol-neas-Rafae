import { createBrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import FlightSearch from "./sales_ux/ui/FlightSearch.jsx";

export const router = createBrowserRouter([
  { path: "/", element: <App /> },
  { path: "/sales", element: <FlightSearch /> },
]);
