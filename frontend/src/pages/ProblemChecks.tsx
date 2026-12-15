import { api } from "../api";
import { memory, Output } from "../results";
import { Badge, Notice, Table, useAction } from "../ui";
import { Part } from "./ProblemCases";

/** The AI proposes inputs. A test case is added only when the judge approves it. */
export function Assistant({ data, setData, url, readOnly, start, busy }: Part & { start: () => void; busy: boolean }) {
  const { busy: saving, run, message } = useAction();
  const approve = (id: number, is_public: boolean) => run(async () =>
    setData(await api(`${url}/proposals/${id}/approve`, "POST", { is_public, weight: 1 })), "Test case added.");
  const reject = (id: number) => run(async () => setData(await api(`${url}/proposals/${id}/reject`, "POST")));
  const running = data.proposal_status === "running";
  return (
    <section className="panel">
      <h2>AI test case assistant</h2>
      <p className="muted">The AI proposes inputs only. Your reference solution produces the expected outputs, and nothing is
        added until you approve it.</p>
      {!readOnly && <button disabled={busy || running} onClick={start}>{running ? "Thinking…" : "Propose test cases"}</button>}
      <div className="spaced">
        {data.proposal_error && <Notice kind="warn">{data.proposal_error}</Notice>}
        {message}
      </div>
      {data.proposals.length > 0 && (
        <Table head={["Input", "Why", "Output of the reference solution", "Source", ""]} empty=""
          rows={data.proposals.map((p: any) => [
            <code className="cut">{p.input.slice(0, 200)}</code>,
            p.reason,
            p.error ? <span className="muted">{p.error}</span> : <code className="cut">{p.expected_output.slice(0, 200)}</code>,
            <small>{p.model}, prompt {p.prompt_version}</small>,
            !readOnly && (
              <div className="actions">
                {!p.error && <button disabled={saving} onClick={() => approve(p.id, false)}>Add as hidden</button>}
                {!p.error && <button disabled={saving} onClick={() => approve(p.id, true)}>Add as public</button>}
                <button disabled={saving} className="danger" onClick={() => reject(p.id)}>Reject</button>
              </div>),
          ])} />
      )}
    </section>
  );
}

/** The reference solution must pass every test case before the problem can be published. */
export function Publish({ data, readOnly, busy, act }: {
  data: any; readOnly: boolean; busy: boolean; act: (path: string, text?: string) => void;
}) {
  const report = data.reference_report?.cases ?? [];
  const status = data.reference_status;
  const published = data.status === "published";
  return (
    <section className="panel">
      <h2>Check and publish</h2>
      <p>Reference check: <Badge>{status === "none" ? "not checked" : status}</Badge>{" "}
        {status === "passed" && `The reference solution passed all ${report.length} test cases within the limits.`}</p>
      {data.reference_report?.compile_output && <Output label="Messages" text={data.reference_report.compile_output} />}
      {report.length > 0 && (
        <Table head={["#", "Visibility", "Verdict", "Time", "Memory", "Output"]} empty=""
          rows={report.map((c: any) => [c.number, c.is_public ? "public" : "hidden", <Badge>{c.verdict}</Badge>,
            `${c.time_ms} ms`, memory(c.memory_kb), c.output && <code className="cut">{c.output.slice(0, 200)}</code>])} />
      )}
      {!published && data.publish_blockers.length > 0 && (
        <Notice kind="warn">Before you can publish: {data.publish_blockers.join(" ")}</Notice>)}
      {!readOnly && (
        <div className="actions">
          <button disabled={busy || status === "running"} onClick={() => act("/check")}>
            {status === "running" ? "Checking…" : "Run reference check"}</button>
          <button className="primary" disabled={busy || published || data.publish_blockers.length > 0}
            onClick={() => act("/publish", "The problem is published.")}>Publish</button>
        </div>
      )}
    </section>
  );
}
