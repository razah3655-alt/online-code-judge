import { FormEvent, ReactNode, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { homeOf, Input, Notice, useAction, User, useUser } from "../ui";

function Card({ title, children, footer }: { title: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="authcard">
      <p className="brand">Online Judge</p>
      <h1>{title}</h1>
      {children}
      {footer && <div className="footer">{footer}</div>}
    </div>
  );
}

// Read the one-time token once and take it out of the address bar.
function useToken() {
  const [token] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "");
  useEffect(() => window.history.replaceState(null, "", window.location.pathname), []);
  return token;
}

export function Login({ admin = false }: { admin?: boolean }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, run, message } = useAction();
  const { setUser } = useUser();
  const navigate = useNavigate();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      const user = await api<User>(admin ? "/auth/admin-login" : "/auth/login", "POST", { email, password });
      setUser(user);
      navigate(homeOf(user));
    });
  };
  return (
    <Card title={admin ? "Admin login" : "Log in"} footer={admin ? <Link to="/login">Judge and student login</Link> : (
      <><Link to="/forgot-password">Forgot password?</Link><Link to="/register">Create a student account</Link>
        <Link to="/resend-verification">Resend verification email</Link><Link to="/admin/login">Admin login</Link></>
    )}>
      <form onSubmit={submit}>
        {message}
        <Input label="Email" type="email" required autoComplete="username" value={email} onChange={setEmail} />
        <Input label="Password" type="password" required autoComplete="current-password" value={password} onChange={setPassword} />
        <button className="primary" disabled={busy}>Log in</button>
      </form>
    </Card>
  );
}

const PASSWORD_HINT = "At least 10 characters with a letter and a digit.";

export function Register() {
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [sent, setSent] = useState("");
  const { busy, run, message } = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => setSent((await api("/auth/register", "POST", form)).message));
  };
  return (
    <Card title="Create a student account" footer={<Link to="/login">Back to login</Link>}>
      {sent ? <Notice kind="good">{sent}</Notice> : (
        <form onSubmit={submit}>
          {message}
          <Input label="Name" required maxLength={120} value={form.name} onChange={(name) => setForm({ ...form, name })} />
          <Input label="Email" type="email" required value={form.email} onChange={(email) => setForm({ ...form, email })} />
          <Input label="Password" type="password" required autoComplete="new-password" hint={PASSWORD_HINT}
            value={form.password} onChange={(password) => setForm({ ...form, password })} />
          <button className="primary" disabled={busy}>Create account</button>
        </form>
      )}
    </Card>
  );
}

export function AskForEmail({ title, path, button }: { title: string; path: string; button: string }) {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState("");
  const { busy, run, message } = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => setSent((await api(path, "POST", { email })).message));
  };
  return (
    <Card title={title} footer={<Link to="/login">Back to login</Link>}>
      {sent ? <Notice kind="good">{sent}</Notice> : (
        <form onSubmit={submit}>
          {message}
          <Input label="Email" type="email" required value={email} onChange={setEmail} />
          <button className="primary" disabled={busy}>{button}</button>
        </form>
      )}
    </Card>
  );
}

export function VerifyEmail() {
  const token = useToken();
  const [done, setDone] = useState("");
  const { busy, run, message } = useAction();
  const confirm = () => run(async () => setDone((await api("/auth/verify-email", "POST", { token })).message));
  return (
    <Card title="Verify your email" footer={<Link to="/login">Go to login</Link>}>
      {message}
      {done ? <Notice kind="good">{done}</Notice> : (
        <button className="primary" disabled={busy} onClick={confirm}>Confirm my email address</button>
      )}
    </Card>
  );
}

export function SetPassword() {
  const token = useToken();
  const [password, setPassword] = useState("");
  const [done, setDone] = useState("");
  const { busy, run, message } = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => setDone((await api("/auth/set-password", "POST", { token, password })).message));
  };
  return (
    <Card title="Choose your password" footer={<Link to="/login">Go to login</Link>}>
      {done ? <Notice kind="good">{done}</Notice> : (
        <form onSubmit={submit}>
          {message}
          <Input label="New password" type="password" required autoComplete="new-password" hint={PASSWORD_HINT}
            value={password} onChange={setPassword} />
          <button className="primary" disabled={busy}>Save password</button>
        </form>
      )}
    </Card>
  );
}
