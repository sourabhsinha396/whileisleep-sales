import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

/** Saves what they type as they go, and when they leave. */
export function useSaved<Text>(
  start: Text,
  send: (text: Text) => Promise<unknown>,
) {
  const [draft, setDraft] = useState(start);
  const saved = useRef(JSON.stringify(draft));
  const latest = useRef(draft);
  latest.current = draft;

  const save = async () => {
    const now = JSON.stringify(latest.current);
    if (now === saved.current) return;
    const before = saved.current;
    saved.current = now;
    try {
      await send(latest.current);
    } catch (error) {
      saved.current = before;
      toast.error(`Your changes weren't saved. ${(error as Error).message}`);
      throw error;
    }
  };
  const saveRef = useRef(save);
  saveRef.current = save;
  const quietly = () => saveRef.current().catch(() => {});

  const text = JSON.stringify(draft);
  // biome-ignore lint/correctness/useExhaustiveDependencies: restarts when the text changes
  useEffect(() => {
    const timer = setTimeout(quietly, 800);
    return () => clearTimeout(timer);
  }, [text]);
  // biome-ignore lint/correctness/useExhaustiveDependencies: only when leaving
  useEffect(() => () => void quietly(), []);

  /** For text that is saved already, such as what we wrote for them. */
  const setSaved = (text: Text) => {
    saved.current = JSON.stringify(text);
    latest.current = text;
    setDraft(text);
  };

  return { draft, setDraft, setSaved, save };
}
