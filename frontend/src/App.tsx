import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "@/components/AppLayout";
import { RequireAuth } from "@/components/RequireAuth";
import { DashboardPage } from "@/pages/DashboardPage";
import { Home } from "@/pages/Home";
import { LLMSettingsPage } from "@/pages/LLMSettingsPage";
import { Login } from "@/pages/Login";
import { MatchingPage } from "@/pages/MatchingPage";
import { MonitoringPage } from "@/pages/MonitoringPage";
import { PipelinePage } from "@/pages/PipelinePage";
import { ProfilePage } from "@/pages/ProfilePage";
import { QATestPage } from "@/pages/QATestPage";
import { Register } from "@/pages/Register";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route element={<RequireAuth />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/matching" element={<MatchingPage />} />
            <Route path="/pipeline" element={<PipelinePage />} />
            <Route path="/monitoring" element={<MonitoringPage />} />
            <Route path="/qa-test" element={<QATestPage />} />
            <Route path="/settings/llm" element={<LLMSettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
