import "monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution";
import "monaco-editor/esm/vs/basic-languages/java/java.contribution";
import "monaco-editor/esm/vs/basic-languages/python/python.contribution";
import "monaco-editor/esm/vs/editor/editor.all";
import * as monaco from "monaco-editor/esm/vs/editor/editor.api";
import EditorWorker from "monaco-editor/esm/vs/editor/editor.worker?worker";
import { useEffect, useRef } from "react";

// Monaco is served by our own web service, so the platform works without internet access.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() };

export default function Editor({ label, value, language, onChange, readOnly = false }: {
  label: string; value: string; language: string; onChange?: (value: string) => void; readOnly?: boolean;
}) {
  const box = useRef<HTMLDivElement>(null);
  const editor = useRef<monaco.editor.IStandaloneCodeEditor>(null);
  const changed = useRef(onChange);
  changed.current = onChange;
  const shown = useRef(value);
  shown.current = value;

  useEffect(() => {
    const created = monaco.editor.create(box.current!, {
      value, language, readOnly, ariaLabel: label, automaticLayout: true, fontSize: 14, tabSize: 4,
      minimap: { enabled: false }, scrollBeyondLastLine: false, padding: { top: 8 },
    });
    created.onDidChangeModelContent(() => {
      // Text that was loaded by the page itself is not an edit by the user.
      if (created.getValue() !== shown.current) changed.current?.(created.getValue());
    });
    editor.current = created;
    return () => {
      created.getModel()?.dispose();
      created.dispose();
    };
  }, []);

  useEffect(() => {
    if (editor.current && editor.current.getValue() !== value) editor.current.setValue(value);
  }, [value]);
  useEffect(() => {
    const model = editor.current?.getModel();
    if (model) monaco.editor.setModelLanguage(model, language);
  }, [language]);
  useEffect(() => editor.current?.updateOptions({ readOnly }), [readOnly]);

  return <div className="editor" ref={box} />;
}
