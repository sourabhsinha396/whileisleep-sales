"use client";

import { Check, X } from "lucide-react";

import { call, type Suggestion } from "@/lib/api";
import { useChange, useSuggestions } from "@/lib/query";

/** What an agent would add here. Each waits for a yes. */
export function Suggestions({
  workspaceKey,
  kind,
  disabled = false,
}: {
  workspaceKey: string;
  kind: Suggestion["kind"];
  disabled?: boolean;
}) {
  const { data = [] } = useSuggestions(workspaceKey);
  const path = `/workspaces/${workspaceKey}/suggestions`;
  const accept = useChange(workspaceKey, (id: number) =>
    call("POST", `${path}/${id}/accept`),
  );
  const dismiss = useChange(workspaceKey, (id: number) =>
    call("DELETE", `${path}/${id}`),
  );
  const rows = data.filter((suggestion) => suggestion.kind === kind);
  if (!rows.length) return null;
  const busy = disabled || accept.isPending || dismiss.isPending;
  return (
    <section
      aria-label="Suggested by your agent"
      className="flex flex-col gap-1 rounded-2xl bg-primary-soft p-2"
    >
      <h2 className="px-4 pt-2 pb-1 text-sm font-semibold text-primary">
        Suggested by your agent
      </h2>
      {rows.map((row) => {
        const title =
          row.kind === "audience" ? row.fields.name : row.fields.text;
        const more = row.kind === "audience" ? row.fields.problem : "";
        return (
          <div
            key={row.id}
            className="flex flex-wrap items-center gap-3 rounded-xl bg-card px-4 py-3"
          >
            <p className="min-w-48 flex-1 text-sm">
              <span className="block font-medium">{title}</span>
              {more ? <span className="block">{more}</span> : null}
              {row.why ? (
                <span className="text-[13px] text-muted-foreground">
                  {row.why}
                </span>
              ) : null}
            </p>
            <button
              type="button"
              disabled={busy}
              onClick={() => accept.mutate(row.id)}
              aria-label={`Add: ${title}`}
              className="btn btn-plain"
            >
              <Check aria-hidden="true" />
              Add
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => dismiss.mutate(row.id)}
              aria-label={`Dismiss: ${title}`}
              className="btn btn-quiet px-2.5!"
            >
              <X aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </section>
  );
}
