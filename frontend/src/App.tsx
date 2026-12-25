import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Spinner } from "./components/ui";
import { LoginPage, RegisterPage } from "./pages/Auth";
import { PatientDashboard } from "./pages/PatientDashboard";
import { InstructionsPage } from "./pages/Instructions";
import { NotificationsPage } from "./pages/Notifications";
import { SymptomsPage } from "./pages/Symptoms";
import { AppointmentsPage } from "./pages/Appointments";
import { ReadinessPage } from "./pages/Readiness";
import { TasksPage } from "./pages/Tasks";
import { CareCirclePage } from "./pages/CareCircle";
import { SettingsPage } from "./pages/Settings";
import { CaregiverPortal } from "./pages/CaregiverPortal";
import { ClinicianPortal } from "./pages/ClinicianPortal";
import { ClinicianPatient } from "./pages/ClinicianPatient";
import { NotYet } from "./pages/NotYet";

function Guard({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Spinner label="Loading" />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (!roles.includes(user.role)) {
    const home = user.role === "clinician" ? "/clinician" : user.role === "caregiver" ? "/caregiver" : "/";
    return <Navigate to={home} replace />;
  }
  return <>{children}</>;
}

function Home() {
  const { user } = useAuth();
  if (user?.role === "clinician") return <Navigate to="/clinician" replace />;
  if (user?.role === "caregiver") return <Navigate to="/caregiver" replace />;
  return <PatientDashboard />;
}

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/" element={<Guard roles={["patient", "caregiver", "clinician"]}><Home /></Guard>} />
        <Route path="/instructions" element={<Guard roles={["patient"]}><InstructionsPage /></Guard>} />
        <Route path="/notifications" element={<Guard roles={["patient", "caregiver", "clinician"]}><NotificationsPage /></Guard>} />
        <Route path="/symptoms" element={<Guard roles={["patient"]}><SymptomsPage /></Guard>} />
        <Route path="/appointments" element={<Guard roles={["patient"]}><AppointmentsPage /></Guard>} />
        <Route path="/readiness" element={<Guard roles={["patient"]}><ReadinessPage /></Guard>} />
        <Route path="/tasks" element={<Guard roles={["patient"]}><TasksPage /></Guard>} />
        <Route path="/care" element={<Guard roles={["patient"]}><CareCirclePage /></Guard>} />
        <Route path="/settings" element={<Guard roles={["patient", "caregiver", "clinician"]}><SettingsPage /></Guard>} />
        <Route path="/caregiver" element={<Guard roles={["caregiver"]}><CaregiverPortal /></Guard>} />
        <Route path="/clinician" element={<Guard roles={["clinician"]}><ClinicianPortal /></Guard>} />
        <Route path="/clinician/:patientId" element={<Guard roles={["clinician"]}><ClinicianPatient /></Guard>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
