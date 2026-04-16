import { createBrowserRouter } from "react-router-dom";
import FlightSearch from "./sales_ux/ui/FlightSearch.jsx";
import DashboardPage from "./dashboard/ui/DashboardPage.jsx";

export const router = createBrowserRouter([
  { path: "/", element: <FlightSearch /> },
  { path: "/sales", element: <FlightSearch /> },
  { path: "/dashboard", element: <DashboardPage /> },
]);

