import { FormEvent, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, formatTime, useApi } from "../api";
import { CaseResults, CompileOutput, LANGUAGE, Output, Verdict } from "../results";
import { Area, Badge, Check, Head, Input, Notice, Shell, useAction, useUser } from "../ui";

const ASSESSMENT: Record<string, [string, string]> = {
  likely_correct: ["Likely correct", "good"], partially_correct: ["Partially correct", "warn"],
  likely_incorrect: ["Likely incorrect", "bad"],
};

// Who answered. The mock follows fixed rules and is not an AI, so it must never look like one.
const SOURCE: Record<string, [string, string]> = {
  model: ["Real AI model", "good"], mock: ["Rule-based mock, not AI", "warn"],
  mock_fallback: ["Rule-based fallback, not AI, not counted", "warn"],
};

function AiJudge({ ai }: { ai: any }) {
  if (!ai || ai.status === "off") return <p className="muted">The AI judge is switched off for this submission.</p>;
  if (ai.status === "pending") return <p role="status"><Badge tone="info">pending</Badge> The AI judge has not answered yet.</p>;
  const unavailable = <Notice kind="warn">The AI judge was unavailable. The score uses the test cases only.</Notice>;
  if (ai.status === "unavailable" && !ai.result) return unavailable;
  const answer = ai.result;
  const [label, tone] = ASSESSMENT[answer.assessment];
  const [sourceLabel, sourceTone] = SOURCE[ai.source] ?? ["Unknown source", "warn"];
  return (
    <>
      {ai.status === "unavailable" && unavailable}
      <p><Badge tone={sourceTone}>{sourceLabel}</Badge> <Badge tone={tone}>{label}</Badge> <strong>{answer.score} of 100</strong>{" "}
        <span className="muted">confidence {Math.round(answer.confidence * 100)}%</span></p>
      <p>{answer.reasoning}</p>
      {answer.issues.length > 0 && (
        <ul>{answer.issues.map((issue: any, i: number) => (
          <li key={i}><strong>{issue.type.replaceAll("_", " ")}</strong>: {issue.description}</li>))}</ul>
      )}
      <p>Time {answer.time_complexity}, space {answer.space_complexity}. {answer.quality_notes}</p>
      <small>Model {ai.model}, prompt {ai.prompt_version}. The AI judge only advises. The judge has the final say.</small>
      <details><summary>Raw answer</summary><pre>{ai.raw_response}</pre></details>
    </>
  );
}

function Marks({ data, readOnly, onSaved }: { data: any; readOnly: boolean; onSaved: (data: any) => void }) {
  const [score, setScore] = useState(data.override_score === null ? "" : String(data.override_score));
  const [feedback, setFeedback] = useState<string>(data.feedback);
  const [reviewed, setReviewed] = useState(true);
  const { busy, run, message } = useAction();
  const save = (event: FormEvent) => {
    event.preventDefault();
    const body = { override_score: score === "" ? null : Number(score), feedback, reviewed };
    void run(async () => onSaved(await api(`/staff/submissions/${data.id}/review`, "PUT", body)), "Review saved.");
  };
  return (
    <section className="panel">
      <h2>Marks</h2>
      {data.status === "finished" && data.automatic_score !== null && (
        <p>Test cases: {Math.round(data.exec_fraction * 100)}% earned, weight {100 - data.ai_weight}%.
          AI judge: weight {data.ai_weight}%.<br />
          Automatic mark: <strong>{data.automatic_score} of {data.marks}</strong>
          {data.overridden && <><br />Mark set by the judge: <strong>{data.override_score} of {data.marks}</strong></>}</p>
      )}
      {message}
      <form onSubmit={save}>
        <fieldset className="plain" disabled={readOnly}>
          <Input label="Override mark" type="number" min={0} max={data.marks} step="any" value={score}
            hint="Leave empty to use the automatic mark." onChange={setScore} />
          <Area label="Feedback for the student" rows={3} value={feedback} onChange={setFeedback} />
          {data.flag_reasons.length > 0 && <Check label="I have reviewed the flag" checked={reviewed} onChange={setReviewed} />}
          {!readOnly && <button className="primary" disabled={busy}>Save review</button>}
        </fieldset>
      </form>
    </section>
  );
}

export function StaffSubmission() {
  const { id } = useParams();
  const readOnly = useUser().user?.role !== "teacher";
  const [waiting, setWaiting] = useState(true);
  const { data, error, reload, setData } = useApi(`/staff/submissions/${id}`, waiting ? 1500 : 0);
  const { busy, run, message } = useAction();
  useEffect(() => {
    if (data) setWaiting(data.status !== "finished" || data.ai?.status === "pending");
  }, [data]);
  const rejudge = () => run(async () => {
    await api(`/staff/submissions/${id}/rejudge`, "POST");
    await reload();
  }, "The submission is being judged again.");

  return (
    <Shell>
      <Head title={`Submission #${id}`}
        note={data && `${data.student}, ${data.problem}, ${LANGUAGE[data.language]}, ${formatTime(data.created_at)}`}>
        {!readOnly && data && <button disabled={busy || data.status !== "finished"} onClick={rejudge}>Rejudge</button>}
      </Head>
      <Notice kind="error">{error}</Notice>
      {message}
      {data && (
        <>
          {data.flag_reasons.length > 0 && (
            <Notice kind={data.reviewed ? "info" : "warn"}>
              <strong>{data.reviewed ? "Reviewed. It was flagged because:" : "Flagged for review"}</strong>
              <ul>{data.flag_reasons.map((reason: string) => <li key={reason}>{reason}</li>)}</ul>
            </Notice>
          )}
          <Verdict item={data} />
          <div className="columns two">
            <section className="panel"><h2>AI judge</h2><AiJudge ai={data.ai} /></section>
            <Marks key={data.id} data={data} readOnly={readOnly} onSaved={setData} />
          </div>
          <Output label="Code" text={data.code} limit={100000} />
          <CompileOutput item={data} />
          {data.results.length > 0 && <><h2>Test cases</h2><CaseResults results={data.results} /></>}
        </>
      )}
    </Shell>
  );
}
