import { FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatTime, useApi } from "../api";
import { CaseResults, CompileOutput, LANGUAGE, Output, Verdict } from "../results";
import { Badge, Head, Input, Notice, Shell, Table, useAction } from "../ui";

export function StudentTests() {
  const { data, error } = useApi<any[]>("/student/tests", 15000);
  const [form, setForm] = useState({ access_code: "", password: "" });
  const { busy, run, message } = useAction();
  const navigate = useNavigate();
  const join = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => navigate(`/student/tests/${(await api("/student/join", "POST", form)).id}`));
  };
  const action = (test: any) => {
    if (test.running) return "Continue";
    if (!test.started_at && test.status === "open") return "Open";
    return "View";
  };
  return (
    <Shell>
      <Head title="My tests" />
      <form className="panel row" onSubmit={join}>
        <Input label="Access code" required maxLength={20} value={form.access_code}
          onChange={(access_code) => setForm({ ...form, access_code })} />
        <Input label="Test password (if there is one)" type="password" autoComplete="off" value={form.password}
          onChange={(password) => setForm({ ...form, password })} />
        <button className="primary" disabled={busy}>Join test</button>
      </form>
      {message}
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["Test", "Status", "Opens", "Closes", "Duration", ""]}
        empty="You have no tests yet. Enter the access code from your teacher above."
        rows={data.map((t) => [
          t.title, <Badge>{t.status}</Badge>, formatTime(t.opens_at), formatTime(t.closes_at), `${t.duration_minutes} min`,
          <div className="actions">
            <Link className="button" to={`/student/tests/${t.id}`}>{action(t)}</Link>
            {t.released && <Link className="button" to={`/student/tests/${t.id}/results`}>Results</Link>}
          </div>,
        ])} />}
    </Shell>
  );
}

export function SubmissionTable({ rows, empty }: { rows: any[]; empty: string }) {
  return <Table head={["#", "Problem", "Language", "Verdict", "Passed", "Score", "Sent", ""]} empty={empty}
    rows={rows.map((s) => [
      s.id, s.problem, LANGUAGE[s.language], <Badge>{s.verdict ?? s.status}</Badge>,
      s.status === "finished" ? `${s.passed} of ${s.total}` : "-",
      s.released ? `${s.score} of ${s.marks}` : "not released",
      <>{formatTime(s.created_at)}{s.is_auto && " (automatic)"}</>,
      <Link to={`/student/submissions/${s.id}`}>Details</Link>,
    ])} />;
}

export function StudentHistory() {
  const { data, error } = useApi<any[]>("/student/submissions", 5000);
  return (
    <Shell>
      <Head title="My submissions" />
      <Notice kind="error">{error}</Notice>
      {data && <SubmissionTable rows={data} empty="You have not submitted anything yet." />}
    </Shell>
  );
}

export function StudentSubmission() {
  const { id } = useParams();
  const [waiting, setWaiting] = useState(true);
  const { data, error } = useApi(`/student/submissions/${id}`, waiting ? 1500 : 0);
  if (data && waiting && data.status === "finished") setWaiting(false);
  return (
    <Shell>
      <Head title={`Submission #${id}`} note={data && `${data.problem}, ${LANGUAGE[data.language]}, ${formatTime(data.created_at)}`}>
        {data && <Link className="button" to={`/student/tests/${data.test_id}`}>Back to the test</Link>}
      </Head>
      <Notice kind="error">{error}</Notice>
      {data && (
        <>
          <Verdict item={data} />
          {data.released && (
            <section className="panel">
              <h2>Result</h2>
              <p><strong>{data.score} of {data.marks} marks</strong></p>
              {data.feedback && <><h3>Feedback from your teacher</h3><p className="text">{data.feedback}</p></>}
              {data.ai_feedback && (
                <>
                  <h3>Comments of the AI judge</h3>
                  <p>{data.ai_feedback.reasoning}</p>
                  {data.ai_feedback.issues.length > 0 && <ul>{data.ai_feedback.issues.map((i: string) => <li key={i}>{i}</li>)}</ul>}
                  <p className="muted">Time {data.ai_feedback.time_complexity}, space {data.ai_feedback.space_complexity}.{" "}
                    {data.ai_feedback.quality_notes}</p>
                  <small>{data.ai_feedback.by_real_ai
                    ? "An AI wrote these comments and it can be wrong. Your teacher has the final say."
                    : "A rule-based checker wrote these comments, not an AI. It can be wrong. Your teacher has the final say."}</small>
                </>
              )}
            </section>
          )}
          <CompileOutput item={data} />
          {data.results.length > 0 && <><h2>Test cases</h2>
            <p className="muted">For hidden test cases you see only the verdict.</p><CaseResults results={data.results} open /></>}
          <Output label="Your code" text={data.code} limit={100000} />
        </>
      )}
    </Shell>
  );
}

export function StudentResults() {
  const { id } = useParams();
  const { data, error } = useApi(`/student/tests/${id}/results`);
  return (
    <Shell>
      <Head title={data ? `Results: ${data.test}` : "Results"} note={data && `Total: ${data.total} of ${data.marks} marks`} />
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["Problem", "Score", "Attempts", ""]} empty=""
        rows={data.problems.map((p: any) => [p.title, `${p.score} of ${p.marks}`, p.attempts,
          p.submission_id ? <Link to={`/student/submissions/${p.submission_id}`}>Details and feedback</Link> : "nothing submitted"])} />}
    </Shell>
  );
}
