"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";

/** Once a look for more is over, says how many are new, or why it didn't work. Call what it returns to start. */
export function useSayNew({
  busy,
  items,
  note,
  one,
  nothing,
}: {
  busy: boolean;
  items: { id: number }[];
  note: string;
  /** What one of them is called, such as "video". */
  one: string;
  nothing: string;
}) {
  const [before, setBefore] = useState<Set<number> | null>(null);
  useEffect(() => {
    if (busy || !before) return;
    // What was found may arrive a moment after the click is answered.
    const wait = setTimeout(() => {
      setBefore(null);
      const fresh = items.filter((item) => !before.has(item.id)).length;
      if (note) toast.error(note);
      else if (fresh)
        toast.success(`${fresh} new ${one}${fresh === 1 ? "" : "s"}`);
      else toast(nothing);
    }, 100);
    return () => clearTimeout(wait);
  }, [busy, before, items, note, one, nothing]);
  return () => setBefore(new Set(items.map((item) => item.id)));
}
