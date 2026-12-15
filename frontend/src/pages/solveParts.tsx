import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";

const AUTOSAVE_MS = 1500;

/** Counts down with the server's clock: the difference to the browser's clock is measured with every answer. */
export function Timer({ endsAt, serverTime, onEnd }: { endsAt: string; serverTime: string; onEnd: () => void }) {
  const offset = useRef(0);
  const ended = useRef(onEnd);
  ended.current = onEnd;
  const [left, setLeft] = useState<number | null>(null);
  useEffect(() => { offset.current = Date.parse(serverTime) - Date.now(); }, [serverTime]);
  useEffect(() => {
    const tick = () => {
      const seconds = Math.max(0, Math.ceil((Date.parse(endsAt) - Date.now() - offset.current) / 1000));
      setLeft(seconds);
      if (seconds === 0) ended.current();
    };
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [endsAt]);
  if (left === null) return null;
  const two = (n: number) => String(n).padStart(2, "0");
  const text = `${two(Math.floor(left / 3600))}:${two(Math.floor(left / 60) % 60)}:${two(left % 60)}`;
  return <span className={`timer ${left < 300 ? "low" : ""}`} role="timer" aria-label="Time left">{text}</span>;
}

/** Saves changed code every 1.5 seconds. Code that could not be saved is tried again. */
export function useAutosave(testId: number) {
  const [state, setState] = useState("");
  const pending = useRef(new Map<string, { problem: number; language: string; code: string }>());
  const line = useRef<Promise<void>>(Promise.resolve()); // one request at a time, so an old save never wins
  const flush = () => {
    line.current = line.current.then(async () => {
      for (const [key, work] of [...pending.current]) {
        pending.current.delete(key);
        try {
          const body = { language: work.language, code: work.code };
          await api(`/student/tests/${testId}/problems/${work.problem}/draft`, "PUT", body, work.code.length < 15000);
          setState(pending.current.size ? "Saving…" : `Saved at ${new Date().toLocaleTimeString()}`);
        } catch (e) {
          setState(`Not saved: ${(e as Error).message}`);
          if ((e as ApiError).status === 0 || (e as ApiError).status >= 500)
            if (!pending.current.has(key)) pending.current.set(key, work);
        }
      }
    });
    return line.current;
  };
  const change = (problem: number, language: string, code: string) => {
    pending.current.set(`${problem}:${language}`, { problem, language, code });
    setState("Saving…");
  };
  useEffect(() => {
    const timer = setInterval(() => { if (pending.current.size) void flush(); }, AUTOSAVE_MS);
    const hide = () => { if (document.visibilityState === "hidden") void flush(); };
    document.addEventListener("visibilitychange", hide);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", hide);
      void flush();
    };
  }, []);
  return { state, change, flush };
}
