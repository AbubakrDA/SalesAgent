import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth } from "./auth";
import { Shell } from "./components/Shell";
import { Channels } from "./pages/Channels";
import { Funnel } from "./pages/Funnel";
import { Inbox } from "./pages/Inbox";
import { Login } from "./pages/Login";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth />}>
        <Route element={<Shell />}>
          <Route path="/inbox" element={<Inbox />} />
          <Route path="/channels" element={<Channels />} />
          <Route path="/funnel" element={<Funnel />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/inbox" replace />} />
    </Routes>
  );
}
