import { FormEvent, useState } from "react";
import { api, formatTime, useApi } from "../api";
import { Badge, Check, Head, Input, Notice, Select, Shell, Table, useAction } from "../ui";

export function AdminDashboard() {
  const { data, error } = useApi("/admin/status", 3000);
  return (
    <Shell>
      <Head title="Dashboard" note="Updates every 3 seconds" />
      <Notice kind="error">{error}</Notice>
      {data && (
        <>
          <h2>System health</h2>
          <div className="tiles">
            {["database", "queue", "worker", "runner"].map((part) => (
              <div className="tile" key={part}><span>{part}</span><Badge>{data.health[part]}</Badge></div>
            ))}
          </div>
          <h2>Submissions</h2>
          <div className="tiles">
            {[["Queued", "queued"], ["Running", "running"], ["Finished", "finished"], ["Failed (internal error)", "failed"]].map(
              ([label, key]) => <div className="tile" key={key}><span>{label}</span><strong>{data.submissions[key]}</strong></div>)}
            <div className="tile"><span>Longest wait now</span><strong>{data.queue.oldest_waiting_seconds} s</strong></div>
          </div>
          <h2>Worker jobs</h2>
          <Table head={["Queue", "Queued", "Running", "Done", "Failed"]} empty=""
            rows={[["judge", "Code judging"], ["ai", "AI judge"], ["mail", "Emails"]].map(([key, label]) => {
              const lane = data.queue.lanes[key];
              return [label, lane.queued, lane.running, lane.done, lane.failed];
            })} />
          <h2>Platform</h2>
          <div className="tiles">
            <div className="tile"><span>Judges</span><strong>{data.users.teacher ?? 0}</strong></div>
            <div className="tile"><span>Students</span><strong>{data.users.student ?? 0}</strong></div>
            <div className="tile"><span>Problems</span><strong>{data.problems}</strong></div>
            <div className="tile"><span>Tests</span><strong>{data.tests}</strong></div>
          </div>
          <h2>Latest failed jobs</h2>
          <Table head={["Job", "Kind", "Record", "Reason", "When"]} empty="No job has failed."
            rows={data.failed_jobs.map((j: any) => [`#${j.id}`, j.kind, j.ref_id, j.error, formatTime(j.finished_at)])} />
        </>
      )}
    </Shell>
  );
}

export function AdminUsers() {
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, reload } = useApi(`/admin/users?q=${encodeURIComponent(search)}&role=${role}&page=${page}`);
  const [form, setForm] = useState({ name: "", email: "", role: "student" });
  const [editing, setEditing] = useState<any>(null);
  const { busy, run, message } = useAction();
  const act = (path: string, method: string, body: unknown, text: string) =>
    run(async () => { await api(path, method, body); await reload(); }, text);

  const create = async (event: FormEvent) => {
    event.preventDefault();
    if (await act("/admin/users", "POST", form, `Account created. An invitation was sent to ${form.email}.`))
      setForm({ ...form, name: "", email: "" });
  };
  const save = async (event: FormEvent) => {
    event.preventDefault();
    const { id, name, email } = editing;
    if (await act(`/admin/users/${id}`, "PATCH", { name, email }, "Account saved.")) setEditing(null);
  };
  const importFile = (file: File | undefined) => {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    void run(async () => {
      const result = await api("/admin/users/import", "POST", body);
      await reload();
      if (result.problems.length) throw new Error(`${result.created} imported. ${result.problems.join("; ")}`);
    }, "All students were imported.");
  };
  const remove = (user: any) => {
    if (window.confirm(`Delete ${user.email} and all their work? This cannot be undone.`))
      void act(`/admin/users/${user.id}`, "DELETE", undefined, "Account deleted.");
  };

  return (
    <Shell>
      <Head title="Accounts" />
      {message}
      <section className="panel">
        <h2>Create an account</h2>
        <form className="row" onSubmit={create}>
          <Input label="Name" required value={form.name} onChange={(name) => setForm({ ...form, name })} />
          <Input label="Email" type="email" required value={form.email} onChange={(email) => setForm({ ...form, email })} />
          <Select label="Role" value={form.role} options={[["student", "Student"], ["teacher", "Judge"]]}
            onChange={(value) => setForm({ ...form, role: value })} />
          <button className="primary" disabled={busy}>Create and invite</button>
        </form>
        <label className="file">Import students from CSV (columns name, email)
          <input type="file" accept=".csv" onChange={(e) => { importFile(e.target.files?.[0]); e.target.value = ""; }} />
        </label>
      </section>
      {editing && (
        <section className="panel">
          <h2>Edit account</h2>
          <form className="row" onSubmit={save}>
            <Input label="New name" required value={editing.name} onChange={(name) => setEditing({ ...editing, name })} />
            <Input label="New email" type="email" required value={editing.email} onChange={(email) => setEditing({ ...editing, email })} />
            <button className="primary" disabled={busy}>Save</button>
            <button type="button" onClick={() => setEditing(null)}>Cancel</button>
          </form>
        </section>
      )}
      <div className="row">
        <Input label="Search" value={search} onChange={(v) => { setSearch(v); setPage(1); }} />
        <Select label="Show" value={role} options={[["", "Everyone"], ["teacher", "Judges"], ["student", "Students"], ["admin", "Admins"]]}
          onChange={(v) => { setRole(v); setPage(1); }} />
      </div>
      <Notice kind="error">{error}</Notice>
      <Table head={["Name", "Email", "Role", "Status", ""]} empty="No accounts match."
        rows={(data?.users ?? []).map((u: any) => [
          u.name, u.email, u.role === "teacher" ? "judge" : u.role,
          <Badge tone={!u.is_active ? "bad" : u.verified ? "good" : "warn"}>
            {!u.is_active ? "deactivated" : u.verified ? "active" : "waiting for verification"}</Badge>,
          u.role === "admin" ? "" : (
            <div className="actions">
              <button onClick={() => setEditing({ ...u })}>Edit</button>
              {!u.verified && (
                <button onClick={() => act(`/admin/users/${u.id}/invite`, "POST", undefined, "Invitation sent again.")}>
                  Invite again</button>)}
              <button onClick={() => act(`/admin/users/${u.id}`, "PATCH", { is_active: !u.is_active }, "Account updated.")}>
                {u.is_active ? "Deactivate" : "Activate"}</button>
              <button className="danger" onClick={() => remove(u)}>Delete</button>
            </div>),
        ])} />
      {data && data.total > 50 && (
        <div className="actions">
          <button disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span>Page {page} of {Math.ceil(data.total / 50)}</span>
          <button disabled={page * 50 >= data.total} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      )}
    </Shell>
  );
}

export function AdminSettings() {
  const { data, error, setData } = useApi("/admin/settings");
  const { busy, run, message } = useAction();
  const change = (values: object) => setData({ ...data, ...values });
  const save = (event: FormEvent) => {
    event.preventDefault();
    const { languages: _, ...body } = data;
    void run(() => api("/admin/settings", "PUT", body), "Settings saved.");
  };
  const toggle = (language: string, on: boolean) => change({
    enabled_languages: on ? [...data.enabled_languages, language] : data.enabled_languages.filter((l: string) => l !== language),
  });
  return (
    <Shell>
      <Head title="Platform settings" note="Mail server and AI provider details are set with environment variables." />
      <Notice kind="error">{error}</Notice>
      {data && (
        <form className="panel" onSubmit={save}>
          {message}
          <fieldset><legend>Enabled languages</legend>
            {Object.entries<string>(data.languages).map(([key, label]) => (
              <Check key={key} label={label} checked={data.enabled_languages.includes(key)} onChange={(on) => toggle(key, on)} />
            ))}
          </fieldset>
          <div className="row">
            <Input label="Highest time limit (ms)" type="number" min={100} max={20000} value={data.max_time_limit_ms}
              onChange={(v) => change({ max_time_limit_ms: Number(v) })} />
            <Input label="Highest memory limit (MB)" type="number" min={32} max={1024} value={data.max_memory_limit_mb}
              onChange={(v) => change({ max_memory_limit_mb: Number(v) })} />
            <Input label="Runs per minute per student" type="number" min={1} max={120} value={data.runs_per_minute}
              onChange={(v) => change({ runs_per_minute: Number(v) })} />
          </div>
          <Check label="AI judge and AI test case assistant" checked={data.ai_enabled} onChange={(v) => change({ ai_enabled: v })} />
          <Check label="Send emails" checked={data.emails_enabled} onChange={(v) => change({ emails_enabled: v })} />
          <Check label="Students can register themselves" checked={data.self_registration}
            onChange={(v) => change({ self_registration: v })} />
          <button className="primary" disabled={busy}>Save settings</button>
        </form>
      )}
    </Shell>
  );
}

export function AdminAudit() {
  const { data, error } = useApi<any[]>("/admin/audit");
  return (
    <Shell>
      <Head title="Audit log" note="The latest 100 important actions" />
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["When", "Who", "Action", "Target"]} empty="Nothing has happened yet."
        rows={data.map((r) => [formatTime(r.at), r.actor, r.action, r.target])} />}
    </Shell>
  );
}

export function AdminEmails() {
  const { data, error } = useApi<any[]>("/admin/emails", 5000);
  return (
    <Shell>
      <Head title="Emails" note="The latest 100 emails" />
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["Created", "To", "Subject", "Status", "Problem"]} empty="No email has been sent yet."
        rows={data.map((r) => [formatTime(r.created_at), r.recipient, r.subject, <Badge>{r.status}</Badge>, r.error])} />}
    </Shell>
  );
}
