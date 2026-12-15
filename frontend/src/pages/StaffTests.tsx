import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatTime, useApi } from "../api";
import { LANGUAGE, Output } from "../results";
import { Badge, Check, Head, Notice, Shell, Table, useAction, useUser } from "../ui";

export function StaffTests() {
  const { user } = useUser();
  const { data, error } = useApi<any[]>("/staff/tests");
  return (
    <Shell>
      <Head title="Tests">
        {user?.role === "teacher" && <Link className="button primary" to="/staff/tests/new">New test</Link>}
      </Head>
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["Title", "Status", "Access code", "Opens", "Closes", "Problems", "Students", "Results"]}
        empty="There are no tests yet."
        rows={data.map((t) => [
          <Link to={`/staff/tests/${t.id}`}>{t.title}</Link>, <Badge>{t.status}</Badge>, <code>{t.access_code}</code>,
          formatTime(t.opens_at), formatTime(t.closes_at), t.problems, t.students,
          t.results_released_at ? "released" : "not released",
        ])} />}
    </Shell>
  );
}

/** One test: its students, their marks, and the buttons to close it and release the results. */
export function StaffTest() {
  const { id } = useParams();
  const url = `/staff/tests/${id}`;
  const readOnly = useUser().user?.role !== "teacher";
  const { data, error, setData, reload } = useApi(url, 10000);
  const { data: results, reload: reloadResults } = useApi<any[]>(`${url}/results`, 5000);
  const [drafts, setDrafts] = useState<{ name: string; items: any[] } | null>(null);
  const { busy, run, message } = useAction();
  const navigate = useNavigate();
  if (!data) return <Shell><Notice kind="error">{error}</Notice></Shell>;

  const close = () => {
    if (window.confirm("End the test now for everyone? Saved work is submitted automatically."))
      void run(async () => setData(await api(`${url}/close`, "POST")), "The test is closed.");
  };
  const release = () => run(async () => setData(await api(`${url}/release`, "POST")),
    "The results are released. Every student who took part gets an email.");
  const remove = () => {
    if (window.confirm("Delete this test?"))
      void run(async () => { await api(url, "DELETE"); navigate("/staff/tests"); });
  };
  const showDrafts = (row: any) => run(async () =>
    setDrafts({ name: row.name, items: await api(`${url}/drafts/${row.enrolment_id}`) }));
  const released = data.results_released_at !== null;

  return (
    <Shell>
      <Head title={data.title} note={<><Badge>{data.status}</Badge> {formatTime(data.opens_at)} to{" "}
        {formatTime(data.closes_at)}, {data.duration_minutes} minutes</>}>
        <Link className="button" to={`/staff/submissions?test_id=${id}`}>Submissions</Link>
        {!readOnly && !released && <Link className="button" to={`${url}/edit`}>Edit</Link>}
        {!readOnly && data.status === "open" && <button disabled={busy} onClick={close}>Close test now</button>}
        {!readOnly && data.status === "closed" && !released &&
          <button className="primary" disabled={busy} onClick={release}>Release results</button>}
        {!readOnly && <button className="danger" disabled={busy} onClick={remove}>Delete</button>}
      </Head>
      {message}
      {released && <Notice kind="good">Results released at {formatTime(data.results_released_at)}.</Notice>}
      <div className="tiles">
        <div className="tile"><span>Access code</span><strong>{data.access_code}</strong></div>
        <div className="tile"><span>Password</span><strong>{data.has_password ? "Yes" : "No"}</strong></div>
        <div className="tile"><span>Scoring</span><strong>{data.score_mode === "all" ? "All or nothing" : "Partial"}</strong></div>
        <div className="tile"><span>Counts</span><strong>{data.count_mode === "best" ? "Best" : "Last"}</strong></div>
      </div>
      <h2>Results</h2>
      {results && <Table head={["Student", "Started", ...data.problems.map((p: any) => `${p.title} (${p.marks})`), "Total", ""]}
        empty="No student has joined yet."
        rows={results.map((r) => [
          <>{r.name}<br /><small>{r.email}</small></>,
          r.started_at ? formatTime(r.started_at) : "not started",
          ...r.problems.map((p: any) => p.submission_id
            ? <Link to={`/staff/submissions/${p.submission_id}`}>{p.score}</Link> : "-"),
          <strong>{r.total}</strong>,
          r.started_at && <button disabled={busy} onClick={() => showDrafts(r)}>Saved work</button>,
        ])} />}
      <a className="button" href={`/api${url}/results.csv`}>Download CSV</a>
      {drafts && (
        <section className="panel spaced">
          <h2>Saved work of {drafts.name}</h2>
          {!drafts.items.length && <p className="muted">Nothing has been saved.</p>}
          {drafts.items.map((d, i) => (
            <Output key={i} label={`${d.problem}, ${LANGUAGE[d.language]}, ${formatTime(d.updated_at)}`} text={d.code} limit={100000} />
          ))}
          <button onClick={() => setDrafts(null)}>Close</button>
        </section>
      )}
      {!readOnly && data.status !== "closed" &&
        <Assign test={data} onDone={async () => { await reload(); await reloadResults(); }} />}
    </Shell>
  );
}

function Assign({ test, onDone }: { test: any; onDone: () => Promise<void> }) {
  const { data } = useApi<any[]>("/staff/students");
  const [chosen, setChosen] = useState<string[]>([]);
  const { busy, run, message } = useAction();
  const enrolled = new Set(test.students.map((s: any) => s.email));
  const free = (data ?? []).filter((s) => !enrolled.has(s.email));
  const assign = () => run(async () => {
    await api(`/staff/tests/${test.id}/students`, "POST", { emails: chosen });
    setChosen([]);
    await onDone();
  }, "Students assigned. They get an email.");
  return (
    <section className="panel spaced">
      <h2>Assign students</h2>
      <p className="muted">You can also give students the access code, so that they join by themselves.</p>
      {message}
      <div className="choices">
        {free.map((s) => (
          <Check key={s.email} label={`${s.name} (${s.email})`} checked={chosen.includes(s.email)}
            onChange={(on) => setChosen(on ? [...chosen, s.email] : chosen.filter((e) => e !== s.email))} />
        ))}
        {data && !free.length && <p className="muted">All students are in this test.</p>}
      </div>
      <div className="actions">
        <button className="primary" disabled={busy || !chosen.length} onClick={assign}>Assign {chosen.length || ""}</button>
        <button disabled={!free.length} onClick={() => setChosen(free.map((s) => s.email))}>Select all</button>
      </div>
    </section>
  );
}
