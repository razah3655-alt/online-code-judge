import { createContext, ReactNode, useContext, useId, useState } from "react";
import Markdown from "react-markdown";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { api } from "./api";

export type User = { id: number; name: string; email: string; role: "admin" | "teacher" | "student" };
export const UserContext = createContext<{ user: User | null; setUser: (user: User | null) => void }>({
  user: null,
  setUser: () => {},
});
export const useUser = () => useContext(UserContext);
export const homeOf = (user: User) => (user.role === "teacher" ? "/staff/problems" : `/${user.role}`);

const MENU: Record<User["role"], [string, string][]> = {
  admin: [["/admin", "Dashboard"], ["/admin/users", "Accounts"], ["/staff/problems", "Problems"], ["/staff/tests", "Tests"],
    ["/staff/submissions", "Submissions"], ["/admin/settings", "Settings"], ["/admin/audit", "Audit log"], ["/admin/emails", "Emails"]],
  teacher: [["/staff/problems", "Problems"], ["/staff/tests", "Tests"], ["/staff/submissions", "Submissions"]],
  student: [["/student", "My tests"], ["/student/history", "My submissions"]],
};

export function Shell({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  const { user, setUser } = useUser();
  const navigate = useNavigate();
  const logout = async () => {
    await api("/auth/logout", "POST").catch(() => {});
    setUser(null);
    navigate(user?.role === "admin" ? "/admin/login" : "/login");
  };
  return (
    <>
      <header className="topbar">
        <Link to={user ? homeOf(user) : "/login"} className="brand">Online Judge</Link>
        <nav aria-label="Main">
          {user && MENU[user.role].map(([to, label]) => (
            <NavLink key={to} to={to} end={to.split("/").length === 2}>{label}</NavLink>
          ))}
        </nav>
        {user && (
          <div className="who">
            <span>{user.name}</span>
            <button className="quiet" onClick={logout}>Log out</button>
          </div>
        )}
      </header>
      <main className={wide ? "wide" : ""}>{children}</main>
    </>
  );
}

export function Head({ title, children, note }: { title: string; children?: ReactNode; note?: ReactNode }) {
  return (
    <div className="head">
      <div>
        <h1>{title}</h1>
        {note && <p className="muted">{note}</p>}
      </div>
      {children && <div className="actions">{children}</div>}
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children(id)}
      {hint && <small>{hint}</small>}
    </div>
  );
}

type InputProps = { label: string; hint?: string; value: string | number; onChange: (value: string) => void } & Omit<
  React.InputHTMLAttributes<HTMLInputElement>, "onChange" | "value">;
export function Input({ label, hint, value, onChange, ...rest }: InputProps) {
  return (
    <Field label={label} hint={hint}>
      {(id) => <input id={id} value={value} onChange={(e) => onChange(e.target.value)} {...rest} />}
    </Field>
  );
}

export function Area({ label, hint, value, onChange, rows = 4, code = false }: {
  label: string; hint?: string; value: string; onChange: (value: string) => void; rows?: number; code?: boolean;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id) => (
        <textarea id={id} rows={rows} className={code ? "code" : ""} value={value} spellCheck={!code}
          onChange={(e) => onChange(e.target.value)} />
      )}
    </Field>
  );
}

export function Select({ label, hint, value, options, onChange }: {
  label: string; hint?: string; value: string; options: [string, string][]; onChange: (value: string) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id) => (
        <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
          {options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
        </select>
      )}
    </Field>
  );
}

export function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="check">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} /> {label}
    </label>
  );
}

export function Notice({ kind = "info", children }: { kind?: "info" | "error" | "good" | "warn"; children: ReactNode }) {
  return children ? <div className={`notice ${kind}`} role={kind === "error" ? "alert" : "status"}>{children}</div> : null;
}

/** Runs an action, blocks double clicks, and keeps the message to show. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const run = async (action: () => Promise<unknown>, success = "") => {
    setBusy(true);
    setError("");
    setDone("");
    try {
      await action();
      setDone(success);
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  };
  const message = <>{error && <Notice kind="error">{error}</Notice>}{done && <Notice kind="good">{done}</Notice>}</>;
  return { busy, run, message };
}

const TONE: Record<string, string> = {
  Accepted: "good", passed: "good", published: "good", ok: "good", sent: "good", solved: "good", open: "good", done: "good",
  "Wrong Answer": "bad", "Runtime Error": "bad", "Compilation Error": "bad", failed: "bad", down: "bad",
  "Time Limit Exceeded": "warn", "Memory Limit Exceeded": "warn", "Output Limit Exceeded": "warn", degraded: "warn",
  attempted: "warn", running: "info", queued: "info", "Internal Error": "info",
};
export function Badge({ children, tone }: { children: string; tone?: string }) {
  return <span className={`badge ${tone ?? TONE[children] ?? ""}`}>{children}</span>;
}

export function Table({ head, rows, empty }: { head: string[]; rows: ReactNode[][]; empty: string }) {
  if (!rows.length) return <p className="empty">{empty}</p>;
  return (
    <div className="scroll">
      <table>
        <thead><tr>{head.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr></thead>
        <tbody>{rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

/** react-markdown never renders raw HTML, so a statement cannot inject scripts. */
export const Rich = ({ text }: { text: string }) => <div className="rich"><Markdown>{text}</Markdown></div>;
