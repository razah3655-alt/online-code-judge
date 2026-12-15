import { lazy, ReactNode, Suspense, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api } from "./api";
import { AdminAudit, AdminDashboard, AdminEmails, AdminSettings, AdminUsers } from "./pages/Admin";
import { AskForEmail, Login, Register, SetPassword, VerifyEmail } from "./pages/Auth";
import { StaffSubmission } from "./pages/StaffSubmission";
import { StaffSubmissions } from "./pages/StaffSubmissions";
import { StaffTest, StaffTests } from "./pages/StaffTests";
import { StudentHistory, StudentResults, StudentSubmission, StudentTests } from "./pages/Student";
import { StaffTestEdit } from "./pages/TestForm";
import "./styles.css";
import { Head, homeOf, Shell, User, UserContext, useUser } from "./ui";

// The code editor is large, so the pages that use it are loaded when they are opened.
const StudentTest = lazy(() => import("./pages/Solve"));
const StaffProblems = lazy(() => import("./pages/StaffProblems").then((m) => ({ default: m.StaffProblems })));
const StaffProblem = lazy(() => import("./pages/StaffProblems").then((m) => ({ default: m.StaffProblem })));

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
const staff = (page: ReactNode) => <Only roles={["teacher", "admin"]}>{page}</Only>;
const student = (page: ReactNode) => <Only roles={["student"]}>{page}</Only>;

function App() {
  const [user, setUser] = useState<User | null>();
  useEffect(() => {
    api("/auth/me").then((r) => setUser(r.user)).catch(() => setUser(null));
  }, []);
  if (user === undefined) return null;
  return (
    <UserContext.Provider value={{ user, setUser }}>
      <BrowserRouter>
        <Suspense fallback={<p className="loading">Loading…</p>}>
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
            <Route path="/staff/problems" element={staff(<StaffProblems />)} />
            <Route path="/staff/problems/:id" element={staff(<StaffProblem />)} />
            <Route path="/staff/tests" element={staff(<StaffTests />)} />
            <Route path="/staff/tests/new" element={staff(<StaffTestEdit />)} />
            <Route path="/staff/tests/:id" element={staff(<StaffTest />)} />
            <Route path="/staff/tests/:id/edit" element={staff(<StaffTestEdit />)} />
            <Route path="/staff/submissions" element={staff(<StaffSubmissions />)} />
            <Route path="/staff/submissions/:id" element={staff(<StaffSubmission />)} />
            <Route path="/student" element={student(<StudentTests />)} />
            <Route path="/student/history" element={student(<StudentHistory />)} />
            <Route path="/student/submissions/:id" element={student(<StudentSubmission />)} />
            <Route path="/student/tests/:id" element={student(<StudentTest />)} />
            <Route path="/student/tests/:id/results" element={student(<StudentResults />)} />
            <Route path="*" element={<Shell><Head title="Page not found" note="Check the address or use the menu." /></Shell>} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </UserContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
