import { Badge, Notice } from "./ui";

export const LANGUAGE: Record<string, string> = { python: "Python", cpp: "C++", java: "Java" };

export const memory = (kb: number | null) => (kb ? `${(kb / 1024).toFixed(1)} MB` : "-");

/** Very large test data would make the page slow, so only the beginning is shown. */
export function Output({ label, text, limit = 4000 }: { label: string; text: string | null; limit?: number }) {
  if (text == null) return null;
  return (
    <div>
      <h3>{label}</h3>
      <pre>{text.slice(0, limit) || "(empty)"}{text.length > limit && `\n… ${text.length - limit} more characters`}</pre>
    </div>
  );
}

/** One row per test case. The server sends no details at all for hidden cases of a student. */
export function CaseResults({ results, open = false }: { results: any[]; open?: boolean }) {
  return (
    <div className="cases">
      {results.map((r) => {
        const title = r.number === 0 ? "Your own input" : `Test case ${r.number}`;
        if (r.hidden && r.stdout == null) {
          return (
            <div className="case" key={r.number}>
              <strong>{title}</strong> <span className="muted">hidden</span> <Badge>{r.verdict}</Badge>
            </div>
          );
        }
        return (
          <details className="case" key={r.number} open={open && r.verdict !== "Accepted"}>
            <summary>
              <strong>{title}</strong> <span className="muted">{r.hidden ? "hidden" : r.number ? "public" : ""}</span>{" "}
              <Badge>{r.verdict}</Badge> <span className="muted">{r.time_ms} ms, {memory(r.memory_kb)}</span>
            </summary>
            <div className="columns">
              <Output label="Input" text={r.input} />
              <Output label="Expected output" text={r.expected_output} />
              <Output label="Actual output" text={r.stdout} />
              {r.stderr && <Output label="Error output" text={r.stderr} />}
            </div>
          </details>
        );
      })}
    </div>
  );
}

/** Live status while the judge works, then the verdict and the number of passed test cases. */
export function Verdict({ item }: { item: any }) {
  if (item.status !== "finished") {
    return <p className="verdict" role="status"><Badge>{item.status}</Badge> Waiting for the judge…</p>;
  }
  return (
    <p className="verdict" role="status">
      <Badge>{item.verdict}</Badge>{" "}
      {item.verdict !== "Compilation Error" && item.verdict !== "Internal Error" &&
        <strong>{item.passed} of {item.total} test cases passed</strong>}
      {item.time_ms !== null && <span className="muted"> {item.time_ms} ms, {memory(item.memory_kb)}</span>}
    </p>
  );
}

export function CompileOutput({ item }: { item: any }) {
  if (item.verdict === "Internal Error") {
    return <Notice kind="info">This was a problem of the platform, not of the code. It does not use up an attempt.</Notice>;
  }
  return item.compile_output ? <Output label="Compiler messages" text={item.compile_output} limit={20000} /> : null;
}
