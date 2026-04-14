import { createBrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import DashboardPage from "./dashboard/ui/DashboardPage.jsx";

export const router = createBrowserRouter([
  { path: "/", element: <App /> },
  { path: "/dashboard", element: <DashboardPage /> },
]);

