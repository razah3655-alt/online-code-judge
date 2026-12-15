import { ReactNode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api } from "./api";
import { AdminAudit, AdminDashboard, AdminEmails, AdminSettings, AdminUsers } from "./pages/Admin";
import { AskForEmail, Login, Register, SetPassword, VerifyEmail } from "./pages/Auth";
import "./styles.css";
import { Head, homeOf, Shell, User, UserContext, useUser } from "./ui";

/** Only for a friendly experience. The server checks the role again on every request. */
function Only({ roles, children }: { roles: User["role"][]; children: ReactNode }) {
  const { user } = useUser();
  if (!user) return <Navigate to={roles[0] === "admin" ? "/admin/login" : "/login"} replace />;
  if (!roles.includes(user.role)) return <Navigate to={homeOf(user)} replace />;
  return children;
}

function Home() {
  const { user } = useUser();
  return <Navigate to={user ? homeOf(user) : "/login"} replace />;
}

const admin = (page: ReactNode) => <Only roles={["admin"]}>{page}</Only>;

function App() {
  const [user, setUser] = useState<User | null>();
  useEffect(() => {
    api("/auth/me").then((r) => setUser(r.user)).catch(() => setUser(null));
  }, []);
  if (user === undefined) return null;
  return (
    <UserContext.Provider value={{ user, setUser }}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/admin/login" element={<Login admin />} />
          <Route path="/register" element={<Register />} />
          <Route path="/verify-email" element={<VerifyEmail />} />
          <Route path="/set-password" element={<SetPassword />} />
          <Route path="/forgot-password" element={
            <AskForEmail key="reset" title="Reset your password" path="/auth/forgot-password" button="Send reset link" />} />
          <Route path="/resend-verification" element={
            <AskForEmail key="verify" title="Verify your email" path="/auth/resend-verification" button="Send a new link" />} />
          <Route path="/admin" element={admin(<AdminDashboard />)} />
          <Route path="/admin/users" element={admin(<AdminUsers />)} />
          <Route path="/admin/settings" element={admin(<AdminSettings />)} />
          <Route path="/admin/audit" element={admin(<AdminAudit />)} />
          <Route path="/admin/emails" element={admin(<AdminEmails />)} />
          <Route path="*" element={<Shell><Head title="Page not found" note="Check the address or use the menu." /></Shell>} />
        </Routes>
      </BrowserRouter>
    </UserContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
