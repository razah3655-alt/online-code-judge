import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, useApi } from "../api";
import { Badge, Head, Notice, Shell, Table, useAction, useUser } from "../ui";
import { ProblemCases } from "./ProblemCases";
import { Assistant, Publish } from "./ProblemChecks";
import { EMPTY, Form, pick, ProblemFields } from "./ProblemForm";

export function StaffProblems() {
  const { user } = useUser();
  const { data, error } = useApi<any[]>("/staff/problems");
  return (
    <Shell>
      <Head title="Problems" note="Your question bank. A problem can be used in many tests.">
        {user?.role === "teacher" && <Link className="button primary" to="/staff/problems/new">New problem</Link>}
      </Head>
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["Title", "Difficulty", "Marks", "Public", "Hidden", "Reference check", "Status"]}
        empty="There are no problems yet."
        rows={data.map((p) => [
          <Link to={`/staff/problems/${p.id}`}>{p.title}</Link>, p.difficulty, p.marks, p.public_cases, p.hidden_cases,
          <Badge>{p.reference_status === "none" ? "not checked" : p.reference_status}</Badge>, <Badge>{p.status}</Badge>,
        ])} />}
    </Shell>
  );
}

export function StaffProblem() {
  const { id } = useParams();
  return <ProblemPage key={id} id={id!} />; // the key starts with a clean page for every problem
}

function ProblemPage({ id }: { id: string }) {
  const isNew = id === "new";
  const url = `/staff/problems/${id}`;
  const readOnly = useUser().user?.role !== "teacher"; // admins can look but not change
  const navigate = useNavigate();
  const [waiting, setWaiting] = useState(false);
  const { data, error, setData } = useApi(isNew ? null : url, waiting ? 1500 : 0);
  const [form, setForm] = useState<Form>(EMPTY);
  const [dirty, setDirty] = useState(false);
  const { busy, run, message } = useAction();

  useEffect(() => {
    if (!data) return;
    setWaiting(data.reference_status === "running" || data.proposal_status === "running");
    if (!dirty) setForm(pick(data));
  }, [data]);

  const change = (values: Partial<Form>) => {
    setForm((now) => ({ ...now, ...values }));
    setDirty(true);
  };
  const save = async () => {
    const saved = await api(isNew ? "/staff/problems" : url, isNew ? "POST" : "PUT", form);
    setDirty(false);
    if (isNew) return navigate(`/staff/problems/${saved.id}`, { replace: true });
    setForm(pick(saved));
    setData(saved);
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(save, "Problem saved.");
  };
  /** Unsaved changes are saved first, so that the server works with what is on the screen. */
  const act = (path: string, text = "") => run(async () => {
    if (dirty) await save();
    setData(await api(`${url}${path}`, "POST"));
  }, text);
  const remove = () => {
    if (window.confirm("Delete this problem and its test cases?"))
      void run(async () => { await api(url, "DELETE"); navigate("/staff/problems"); });
  };
  const rejudge = () => {
    if (window.confirm("Judge all submissions of this problem again?"))
      void run(() => api(`${url}/rejudge`, "POST"), "The submissions are being judged again.");
  };

  if (!isNew && !data) return <Shell><Notice kind="error">{error}</Notice></Shell>;
  return (
    <Shell>
      <Head title={isNew ? "New problem" : data.title}
        note={data && <><Badge>{data.status}</Badge> {data.public_cases} public and {data.hidden_cases} hidden test cases</>}>
        {data && !readOnly && (
          <>
            <button disabled={busy} onClick={rejudge}>Rejudge all</button>
            <button disabled={busy} onClick={() => act("/archive")}>{data.status === "archived" ? "Restore" : "Archive"}</button>
            <button disabled={busy} className="danger" onClick={remove}>Delete</button>
          </>
        )}
      </Head>
      <Notice kind="error">{error}</Notice>
      <form onSubmit={submit}>
        <ProblemFields form={form} change={change} readOnly={readOnly} isNew={isNew} />
        {!readOnly && <button className="primary" disabled={busy}>{isNew ? "Create problem" : "Save problem"}</button>}
        {dirty && <span className="muted"> You have unsaved changes.</span>}
      </form>
      <div className="spaced">{message}</div>
      {data && (
        <>
          <ProblemCases data={data} setData={setData} url={url} readOnly={readOnly} />
          <Assistant data={data} setData={setData} url={url} readOnly={readOnly} busy={busy} start={() => act("/proposals")} />
          <Publish data={data} readOnly={readOnly} busy={busy} act={act} />
        </>
      )}
    </Shell>
  );
}
