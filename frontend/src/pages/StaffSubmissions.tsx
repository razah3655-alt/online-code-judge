import { useSearchParams, Link } from "react-router-dom";
import { formatTime, useApi } from "../api";
import { LANGUAGE } from "../results";
import { Badge, Check, Head, Notice, Select, Shell, Table } from "../ui";

/** All submissions, with filters that are kept in the address so that a filtered list can be linked. */
export function StaffSubmissions() {
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page") ?? 1);
  const { data, error } = useApi(`/staff/submissions?${params}`, 4000);
  const { data: tests } = useApi<any[]>("/staff/tests");
  const { data: problems } = useApi<any[]>("/staff/problems");
  const filter = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    next.delete("page");
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  };
  const options = (items: any[] | null, all: string): [string, string][] =>
    [["", all], ...(items ?? []).map((i): [string, string] => [String(i.id), i.title])];

  return (
    <Shell>
      <Head title="Submissions" note={data && `${data.total} in total`} />
      <div className="row">
        <Select label="Test" value={params.get("test_id") ?? ""} options={options(tests, "All tests")}
          onChange={(v) => filter("test_id", v)} />
        <Select label="Problem" value={params.get("problem_id") ?? ""} options={options(problems, "All problems")}
          onChange={(v) => filter("problem_id", v)} />
        <Check label="Only flagged for review" checked={params.get("flagged") === "true"}
          onChange={(on) => filter("flagged", on ? "true" : "")} />
      </div>
      <Notice kind="error">{error}</Notice>
      {data && <Table head={["#", "Student", "Problem", "Language", "Verdict", "Passed", "Score", "Review", "Sent"]}
        empty="No submissions match."
        rows={data.submissions.map((s: any) => [
          <Link to={`/staff/submissions/${s.id}`}>#{s.id}</Link>, s.student, s.problem, LANGUAGE[s.language],
          <Badge>{s.status === "finished" ? s.verdict : s.status}</Badge>,
          s.status === "finished" ? `${s.passed} of ${s.total}` : "-",
          s.score === null ? "-" : `${s.score} of ${s.marks}${s.overridden ? " (set by judge)" : ""}`,
          s.flagged ? <Badge tone="warn">flagged</Badge> : "", formatTime(s.created_at),
        ])} />}
      {data && data.total > 50 && (
        <div className="actions">
          <button disabled={page === 1} onClick={() => filter("page", String(page - 1))}>Previous</button>
          <span>Page {page} of {Math.ceil(data.total / 50)}</span>
          <button disabled={page * 50 >= data.total} onClick={() => filter("page", String(page + 1))}>Next</button>
        </div>
      )}
    </Shell>
  );
}
