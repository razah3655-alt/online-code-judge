import Editor from "../Editor";
import { LANGUAGE } from "../results";
import { Area, Check, Input, Select } from "../ui";

const LANGUAGES: [string, string][] = Object.entries(LANGUAGE);

export const EMPTY = {
  title: "", statement: "", input_format: "", output_format: "", constraints: "", difficulty: "easy", tags: [] as string[],
  time_limit_ms: 2000, memory_limit_mb: 256, marks: 10, starter_code: {} as Record<string, string>, compare_mode: "trailing",
  float_tolerance: 0.000001, public_cases_count: false, stop_on_first_failure: false, ai_weight: 20, marking_notes: "",
  reference_language: "python", reference_code: "",
};
export type Form = typeof EMPTY;

/** The editable fields of a problem that came from the server. */
export const pick = (data: any): Form =>
  Object.fromEntries(Object.keys(EMPTY).map((key) => [key, data[key]])) as Form;

export function ProblemFields({ form, change, readOnly, isNew }: {
  form: Form; change: (values: Partial<Form>) => void; readOnly: boolean; isNew: boolean;
}) {
  const changeStarter = (language: string, text: string) => {
    const { [language]: _, ...rest } = form.starter_code;
    // A new problem gets the default starter code for every language that is left out.
    change({ starter_code: text || !isNew ? { ...rest, [language]: text } : rest });
  };
  return (
    <fieldset className="plain" disabled={readOnly}>
      <section className="panel">
        <h2>Problem</h2>
        <div className="row">
          <Input label="Title" required maxLength={120} value={form.title} onChange={(title) => change({ title })} />
          <Select label="Difficulty" value={form.difficulty} options={[["easy", "Easy"], ["medium", "Medium"], ["hard", "Hard"]]}
            onChange={(difficulty) => change({ difficulty })} />
          <Input label="Tags (separated by commas)" value={form.tags.join(",")}
            onChange={(text) => change({ tags: text ? text.split(",").map((t) => t.trimStart()) : [] })} />
        </div>
        <Area label="Statement (Markdown)" rows={6} value={form.statement} onChange={(statement) => change({ statement })} />
        <div className="row top">
          <Area label="Input format" rows={3} value={form.input_format} onChange={(input_format) => change({ input_format })} />
          <Area label="Output format" rows={3} value={form.output_format} onChange={(output_format) => change({ output_format })} />
          <Area label="Constraints" rows={3} value={form.constraints} onChange={(constraints) => change({ constraints })} />
        </div>
      </section>
      <section className="panel">
        <h2>Judging and marks</h2>
        <div className="row top">
          <Input label="Marks" type="number" min={0.5} step={0.5} value={form.marks} onChange={(v) => change({ marks: Number(v) })} />
          <Input label="Time limit (ms)" type="number" min={100} value={form.time_limit_ms} hint="Java gets twice this time."
            onChange={(v) => change({ time_limit_ms: Number(v) })} />
          <Input label="Memory limit (MB)" type="number" min={32} value={form.memory_limit_mb}
            onChange={(v) => change({ memory_limit_mb: Number(v) })} />
          <Input label="AI judge weight (%)" type="number" min={0} max={100} value={form.ai_weight}
            hint="The test cases get the rest. 0 turns the AI judge off." onChange={(v) => change({ ai_weight: Number(v) })} />
        </div>
        <div className="row top">
          <Select label="Compare output" value={form.compare_mode} onChange={(compare_mode) => change({ compare_mode })}
            options={[["trailing", "Ignore trailing whitespace"], ["exact", "Exact match"], ["token", "Word by word"],
              ["float", "Numbers with a tolerance"]]} />
          {form.compare_mode === "float" && <Input label="Tolerance" type="number" min={0} max={1} step="any"
            value={form.float_tolerance} onChange={(v) => change({ float_tolerance: Number(v) })} />}
        </div>
        <Check label="Public test cases also count toward the marks" checked={form.public_cases_count}
          onChange={(public_cases_count) => change({ public_cases_count })} />
        <Check label="Stop at the first failed test case" checked={form.stop_on_first_failure}
          onChange={(stop_on_first_failure) => change({ stop_on_first_failure })} />
        <Area label="Marking notes for the AI judge" rows={2} value={form.marking_notes}
          hint="Students never see these notes. Do not write hidden test data here, because the notes are sent to the AI provider."
          onChange={(marking_notes) => change({ marking_notes })} />
      </section>
      <section className="panel">
        <h2>Reference solution</h2>
        <Select label="Language of the reference solution" value={form.reference_language} options={LANGUAGES}
          onChange={(reference_language) => change({ reference_language })} />
        <Editor label="Reference solution" value={form.reference_code} language={form.reference_language}
          readOnly={readOnly} onChange={(reference_code) => change({ reference_code })} />
      </section>
      <details className="panel">
        <summary>Starter code</summary>
        {LANGUAGES.map(([key, label]) => (
          <Area key={key} label={label} code rows={6} value={form.starter_code[key] ?? ""}
            hint={isNew ? "Leave empty for the default starter code." : undefined}
            onChange={(text) => changeStarter(key, text)} />
        ))}
      </details>
    </fieldset>
  );
}
