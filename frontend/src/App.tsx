import { Route, Routes } from "react-router-dom";
import Layout from "@/components/Layout";
import { useSession } from "@/lib/auth";
import Login from "@/pages/Login";
import Assistant from "@/pages/Assistant";
import Dashboard from "@/pages/Dashboard";
import Diagnose from "@/pages/Diagnose";
import { HistoryDetail, HistoryList } from "@/pages/History";
import ObdExplorer from "@/pages/ObdExplorer";
import VehicleDetail from "@/pages/VehicleDetail";
import Vehicles from "@/pages/Vehicles";

export default function App() {
  const session = useSession();
  if (!session) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="vehicles" element={<Vehicles />} />
        <Route path="vehicles/:id" element={<VehicleDetail />} />
        <Route path="diagnose" element={<Diagnose />} />
        <Route path="obd" element={<ObdExplorer />} />
        <Route path="assistant" element={<Assistant />} />
        <Route path="history" element={<HistoryList />} />
        <Route path="history/:id" element={<HistoryDetail />} />
        <Route path="*" element={<div className="text-muted">Page not found.</div>} />
      </Route>
    </Routes>
  );
}
