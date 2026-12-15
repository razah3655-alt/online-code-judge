import { FormEvent, useState } from "react";
import { api } from "../api";
import { Area, Badge, Input, Select, Table, useAction } from "../ui";

export type Part = { data: any; setData: (data: any) => void; url: string; readOnly: boolean };
const NEW_CASE = { id: 0, input: "", expected_output: "", is_public: false, weight: 1 };

/** Public and hidden test cases of a problem: list, add, edit, delete and import. */
export function ProblemCases({ data, setData, url, readOnly }: Part) {
  const [editing, setEditing] = useState<typeof NEW_CASE | null>(null);
  const { busy, run, message } = useAction();

  const save = (event: FormEvent) => {
    event.preventDefault();
    const { id, ...body } = editing!;
    void run(async () => {
      setData(await api(id ? `${url}/cases/${id}` : `${url}/cases`, id ? "PUT" : "POST", body));
      setEditing(id ? null : { ...NEW_CASE, is_public: body.is_public });
    }, "Test case saved.");
  };
  const importFile = (file: File | undefined) => {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    void run(async () => setData(await api(`${url}/cases/import`, "POST", body)), "Test cases imported.");
  };
  const remove = (id: number) => {
    if (window.confirm("Delete this test case?"))
      void run(async () => setData(await api(`${url}/cases/${id}`, "DELETE")), "Test case deleted.");
  };
  const edit = ({ id, input, expected_output, is_public, weight }: any) =>
    setEditing({ id, input, expected_output, is_public, weight });

  return (
    <section className="panel">
      <h2>Test cases</h2>
      <p className="muted">Public test cases are shown to students as examples. Hidden ones never leave the server.
        You need at least 2 public and 8 hidden test cases.</p>
      <Table head={["#", "Visibility", "Input", "Expected output", "Weight", ""]} empty="There are no test cases yet."
        rows={data.cases.map((c: any) => [
          c.number, <Badge tone={c.is_public ? "info" : ""}>{c.is_public ? "public" : "hidden"}</Badge>,
          <code className="cut">{c.input.slice(0, 80)}</code>, <code className="cut">{c.expected_output.slice(0, 80)}</code>,
          c.weight,
          !readOnly && (
            <div className="actions">
              <button onClick={() => edit(c)}>Edit</button>
              <button className="danger" onClick={() => remove(c.id)}>Delete</button>
            </div>),
        ])} />
      {message}
      {!readOnly && !editing && (
        <div className="actions">
          <button onClick={() => setEditing(NEW_CASE)}>Add test case</button>
          <label className="file">Import JSON, CSV or ZIP
            <input type="file" accept=".json,.csv,.zip" onChange={(e) => { importFile(e.target.files?.[0]); e.target.value = ""; }} />
          </label>
        </div>
      )}
      {editing && (
        <form onSubmit={save}>
          <h3>{editing.id ? "Edit test case" : "New test case"}</h3>
          <div className="row top">
            <Area label="Test input" code rows={4} value={editing.input} onChange={(input) => setEditing({ ...editing, input })} />
            <Area label="Expected output" code rows={4} value={editing.expected_output}
              onChange={(expected_output) => setEditing({ ...editing, expected_output })} />
          </div>
          <div className="row">
            <Select label="Visibility" value={editing.is_public ? "public" : "hidden"}
              options={[["hidden", "Hidden"], ["public", "Public"]]}
              onChange={(v) => setEditing({ ...editing, is_public: v === "public" })} />
            <Input label="Weight" type="number" min={0} step="any" value={editing.weight}
              onChange={(v) => setEditing({ ...editing, weight: Number(v) })} />
            <button className="primary" disabled={busy}>Save test case</button>
            <button type="button" onClick={() => setEditing(null)}>Close</button>
          </div>
        </form>
      )}
    </section>
  );
}
