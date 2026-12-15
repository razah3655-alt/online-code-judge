import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, formatTime, useApi } from "../api";
import Editor from "../Editor";
import { CaseResults, CompileOutput, LANGUAGE, Output, Verdict } from "../results";
import { Area, Badge, Check, Head, Notice, Rich, Select, Shell, useAction } from "../ui";
import { Timer, useAutosave } from "./solveParts";
import { SubmissionTable } from "./Student";

/** A test before the start, while it runs, and after the time is over. */
export default function StudentTest() {
  const { id } = useParams();
  const { data, error, reload } = useApi(`/student/tests/${id}`, 15000);
  const { busy, run, message } = useAction();
  if (!data) return <Shell><Notice kind="error">{error}</Notice></Shell>;
  if (data.running) return <Solve test={data} reload={reload} connection={error} />;
  if (data.started_at) return <Finished test={data} />;
  return (
    <Shell>
      <Head title={data.title} note={`${data.problem_count} problems, ${data.duration_minutes} minutes`} />
      {message}
      <section className="panel">
        {data.description && <Rich text={data.description} />}
        <p>You can start between {formatTime(data.opens_at)} and {formatTime(data.closes_at)}.</p>
        <ul>
          <li>The timer starts when you press Start and cannot be paused.</li>
          <li>Your code is saved while you type. When the time is over, your saved code is submitted for you.</li>
          <li>An AI also reads the code you submit and advises your teacher. Your teacher has the final say on every mark.</li>
        </ul>
        {data.status === "open"
          ? <button className="primary" disabled={busy} onClick={() => run(async () => { await api(`/student/tests/${id}/start`, "POST"); await reload(); })}>Start</button>
          : <Notice kind="warn">{data.status === "upcoming" ? "This test has not opened yet." : "This test is closed."}</Notice>}
      </section>
    </Shell>
  );
}

function Finished({ test }: { test: any }) {
  const { data } = useApi<any[]>(`/student/submissions?test_id=${test.id}`, 3000);
  return (
    <Shell>
      <Head title={test.title} note={`Your time ended at ${formatTime(test.ends_at)}`}>
        {test.released && <Link className="button primary" to={`/student/tests/${test.id}/results`}>See results</Link>}
      </Head>
      <Notice kind="info">
        {test.released ? "The results are released." : "This test is over for you. Your last saved code was submitted automatically. Your teacher will release the results."}
      </Notice>
      {data && <SubmissionTable rows={data} empty="You did not submit anything in this test." />}
    </Shell>
  );
}

function Solve({ test, reload, connection }: { test: any; reload: () => Promise<void>; connection: string }) {
  const [current, setCurrent] = useState<number>(test.problems[0].id);
  const [languages, setLanguages] = useState<Record<number, string>>({});
  const [codes, setCodes] = useState<Record<string, string>>({});
  const [latest, setLatest] = useState<Record<number, any>>({}); // the last run or submission per problem
  const [ownInput, setOwnInput] = useState<string | null>(null);
  const { busy, run, message } = useAction();
  const autosave = useAutosave(test.id);

  const problem = test.problems.find((p: any) => p.id === current);
  const usable = Object.keys(test.languages);
  const language = [languages[current], problem.last_language, usable[0]].find((l) => usable.includes(l));
  const key = `${current}:${language}`;
  const code = codes[key] ?? problem.drafts[language] ?? problem.starter_code[language] ?? "";
  const result = latest[current];
  const judging = result && result.status !== "finished";

  // After a reload of the page, continue to show a submission that is still being judged.
  useEffect(() => {
    api<any[]>(`/student/submissions?test_id=${test.id}`).then((rows) => {
      const waiting = rows.filter((s) => s.status !== "finished").map((s) => [s.problem_id, { ...s, results: [] }]);
      setLatest((now) => ({ ...Object.fromEntries(waiting), ...now }));
    }).catch(() => {});
  }, [test.id]);

  useEffect(() => {
    if (!judging) return;
    const timer = setTimeout(async () => {
      try {
        const next = await api(`/student/submissions/${result.id}`);
        setLatest((now) => ({ ...now, [current]: next }));
        if (next.status === "finished" && next.kind === "submit") await reload();
      } catch {
        setLatest((now) => ({ ...now, [current]: { ...result } })); // try again
      }
    }, 1000);
    return () => clearTimeout(timer);
  }, [result, current]);

  const edit = (value: string) => {
    setCodes((now) => ({ ...now, [key]: value }));
    autosave.change(current, language, value);
  };
  const send = (kind: "run" | "submit") => run(async () => {
    await autosave.flush();
    const body = kind === "run" ? { language, code, custom_input: ownInput } : { language, code };
    const sent = await api(`/student/tests/${test.id}/problems/${current}/${kind}`, "POST", body);
    setLatest((now) => ({ ...now, [current]: sent }));
  });

  return (
    <Shell wide>
      <div className="solve">
        <div className="solvebar">
          <strong>{test.title}</strong>
          <nav aria-label="Problems">
            {test.problems.map((p: any, i: number) => (
              <button key={p.id} className={p.id === current ? "tab on" : "tab"} aria-current={p.id === current}
                onClick={() => setCurrent(p.id)}>{i + 1}. {p.title} <Badge>{p.progress}</Badge></button>
            ))}
          </nav>
          <Timer endsAt={test.ends_at} serverTime={test.server_time} onEnd={() => void autosave.flush().then(reload)} />
        </div>
        <section className="statement" aria-label="Problem">
          <h1>{problem.title}</h1>
          <p className="muted">{problem.difficulty}, {problem.marks} marks, time limit {problem.time_limit_ms[language!]} ms,
            memory limit {problem.memory_limit_mb} MB</p>
          <Rich text={problem.statement} />
          {problem.input_format && <><h2>Input</h2><Rich text={problem.input_format} /></>}
          {problem.output_format && <><h2>Output</h2><Rich text={problem.output_format} /></>}
          {problem.constraints && <><h2>Constraints</h2><p className="text">{problem.constraints}</p></>}
          {problem.examples.map((example: any, i: number) => (
            <div key={i}>
              <h2>Example {i + 1}</h2>
              <div className="columns"><Output label="Input" text={example.input} /><Output label="Output" text={example.expected_output} /></div>
            </div>
          ))}
        </section>
        <section className="work" aria-label="Your solution">
          <div className="toolbar">
            <Select label="Language" value={language!} options={usable.map((l) => [l, test.languages[l]])}
              onChange={(value) => setLanguages({ ...languages, [current]: value })} />
            <button onClick={() => { if (window.confirm("Replace your code with the starter code?")) edit(problem.starter_code[language!] ?? ""); }}>
              Reset code</button>
            <span className="muted saved" role="status">{autosave.state}</span>
            <button disabled={busy || judging} onClick={() => send("run")}>Run</button>
            <button className="primary" disabled={busy || judging || !problem.submissions_left} onClick={() => send("submit")}>Submit</button>
          </div>
          <Editor key={key} label="Code editor" value={code} language={language!} onChange={edit} />
          <div className="output">
            {connection && <Notice kind="error">{connection}</Notice>}
            {message}
            <Check label="Also run with my own input" checked={ownInput !== null} onChange={(on) => setOwnInput(on ? "" : null)} />
            {ownInput !== null && <Area label="My input" code rows={3} value={ownInput} onChange={setOwnInput} />}
            {result ? (
              <>
                <h2>{result.kind === "run" ? "Run on the public test cases" : `Submission #${result.id}`}</h2>
                <Verdict item={result} />
                {!judging && <><CompileOutput item={result} /><CaseResults results={result.results} open /></>}
              </>
            ) : <p className="muted">Run tests your code on the public examples. Submit sends it to the judge with all test cases.</p>}
            <p className="muted">{problem.submissions_left} submissions left for this problem. {LANGUAGE[language!]} code is saved separately per language.</p>
          </div>
        </section>
      </div>
    </Shell>
  );
}
