import { FormEvent, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, useApi } from "../api";
import { LANGUAGE } from "../results";
import { Area, Check, Head, Input, Notice, Select, Shell, useAction } from "../ui";

/** For <input type="datetime-local">, which works in the time zone of the browser. */
const toLocal = (date: Date) => new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
const toggle = <T,>(list: T[], item: T, on: boolean) => (on ? [...list, item] : list.filter((x) => x !== item));
const WEEK = 7 * 24 * 3600 * 1000;

/** Create a test, or edit one. */
export function StaffTestEdit() {
  const { id } = useParams();
  const isNew = id === undefined;
  const navigate = useNavigate();
  const { data, error } = useApi(isNew ? null : `/staff/tests/${id}`);
  const { data: problems } = useApi<any[]>("/staff/problems");
  const { busy, run, message } = useAction();
  const [form, setForm] = useState({
    title: "", description: "", opens: toLocal(new Date()), closes: toLocal(new Date(Date.now() + WEEK)),
    duration_minutes: 60, access_code: "", languages: Object.keys(LANGUAGE), max_submissions: 20, score_mode: "partial",
    count_mode: "best", wrong_penalty: 0, show_ai_feedback: true, problem_ids: [] as number[],
  });
  const [password, setPassword] = useState("");
  const [removePassword, setRemovePassword] = useState(false);
  const change = (values: Partial<typeof form>) => setForm({ ...form, ...values });

  useEffect(() => {
    if (!data) return;
    const { title, description, duration_minutes, access_code, languages, max_submissions, score_mode, count_mode,
      wrong_penalty, show_ai_feedback, problem_ids } = data;
    setForm({
      title, description, duration_minutes, access_code, languages, max_submissions, score_mode, count_mode,
      wrong_penalty, show_ai_feedback, problem_ids,
      opens: toLocal(new Date(data.opens_at)), closes: toLocal(new Date(data.closes_at)),
    });
  }, [data]);

  const save = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      const { opens, closes, ...rest } = form;
      const saved = await api(isNew ? "/staff/tests" : `/staff/tests/${id}`, isNew ? "POST" : "PUT", {
        ...rest, opens_at: new Date(opens).toISOString(), closes_at: new Date(closes).toISOString(),
        password: removePassword ? "" : password || null, // null keeps the current password
      });
      navigate(`/staff/tests/${saved.id}`);
    });
  };
  const choices = (problems ?? []).filter((p) => p.status === "published" || form.problem_ids.includes(p.id));

  return (
    <Shell>
      <Head title={isNew ? "New test" : "Edit test"} note="Times are in the time zone of your computer." />
      <Notice kind="error">{error}</Notice>
      <form onSubmit={save}>
        <section className="panel">
          <h2>Test</h2>
          <Input label="Title" required maxLength={120} value={form.title} onChange={(title) => change({ title })} />
          <Area label="Description" rows={2} value={form.description} onChange={(description) => change({ description })} />
          <div className="row top">
            <Input label="Opens" type="datetime-local" required value={form.opens} onChange={(opens) => change({ opens })} />
            <Input label="Closes" type="datetime-local" required value={form.closes} onChange={(closes) => change({ closes })} />
            <Input label="Duration (minutes)" type="number" min={1} max={1440} value={form.duration_minutes}
              onChange={(v) => change({ duration_minutes: Number(v) })} />
          </div>
          <div className="row top">
            <Input label="Access code" maxLength={20} pattern="[A-Za-z0-9\-]*" value={form.access_code}
              hint="Leave empty to create one." onChange={(access_code) => change({ access_code })} />
            <Input label="Password (optional)" type="password" autoComplete="new-password" maxLength={100} value={password}
              hint={data?.has_password ? "Leave empty to keep the current password." : undefined} onChange={setPassword} />
          </div>
          {data?.has_password && <Check label="Remove the password" checked={removePassword} onChange={setRemovePassword} />}
        </section>
        <section className="panel">
          <h2>Problems</h2>
          {choices.map((p) => (
            <Check key={p.id} label={`${p.title} (${p.marks} marks)`} checked={form.problem_ids.includes(p.id)}
              onChange={(on) => change({ problem_ids: toggle(form.problem_ids, p.id, on) })} />
          ))}
          {problems && !choices.length && <p className="empty">You have no published problems. Publish a problem first.</p>}
          <small>Students see the problems in the order you choose them.</small>
        </section>
        <section className="panel">
          <h2>Rules</h2>
          <fieldset><legend>Allowed languages</legend>
            {Object.entries(LANGUAGE).map(([key, label]) => (
              <Check key={key} label={label} checked={form.languages.includes(key)}
                onChange={(on) => change({ languages: toggle(form.languages, key, on) })} />
            ))}
          </fieldset>
          <div className="row top">
            <Select label="Scoring" value={form.score_mode} onChange={(score_mode) => change({ score_mode })}
              options={[["partial", "Partial: marks per passed test case"], ["all", "All or nothing"]]} />
            <Select label="Submission that counts" value={form.count_mode} onChange={(count_mode) => change({ count_mode })}
              options={[["best", "Best"], ["last", "Last"]]} />
            <Input label="Submissions per problem" type="number" min={1} max={200} value={form.max_submissions}
              onChange={(v) => change({ max_submissions: Number(v) })} />
            <Input label="Penalty per wrong attempt (marks)" type="number" min={0} step="any" value={form.wrong_penalty}
              onChange={(v) => change({ wrong_penalty: Number(v) })} />
          </div>
          <Check label="Show the comments of the AI judge to students after the release" checked={form.show_ai_feedback}
            onChange={(show_ai_feedback) => change({ show_ai_feedback })} />
        </section>
        {message}
        <button className="primary" disabled={busy || !form.problem_ids.length || !form.languages.length}>
          {isNew ? "Create test" : "Save test"}</button>
      </form>
    </Shell>
  );
}
