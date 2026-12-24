"use client";

import { Loader2, Plus, X } from "lucide-react";
import { useRef } from "react";
import { toast } from "sonner";

import { FormError } from "@/components/shell/fields";
import { call, type YouTube } from "@/lib/api";
import { useChange } from "@/lib/query";

export const INPUT =
  "h-10 min-w-0 flex-1 rounded-lg border border-input bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-primary/15";

const found = (n: number) =>
  n ? `${n} outlier${n === 1 ? "" : "s"}` : "No outliers yet";

/** What we look at: topics across all of YouTube, and channels they picked. */
export function Searches({
  workspaceKey,
  data,
}: {
  workspaceKey: string;
  data: YouTube;
}) {
  const path = `/workspaces/${workspaceKey}/youtube`;
  const form = useRef<HTMLFormElement>(null);
  const topic = useChange(workspaceKey, async (text: string) => {
    const made = await call<{ outliers: number }>("POST", `${path}/topics`, {
      topic: text,
    });
    toast.success(`${found(made.outliers)} for "${text}"`);
    form.current?.reset();
  });
  const channel = useChange(workspaceKey, (text: string) =>
    call("POST", `${path}/channels`, { channel: text }),
  );
  const remove = useChange(workspaceKey, (what: string) =>
    call("DELETE", `${path}/${what}`),
  );
  return (
    <>
      <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-6">
        <div>
          <h2 className="font-semibold">Topics</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            What would your buyers search for? We look across all of YouTube.
          </p>
        </div>
        <form
          ref={form}
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const fields = new FormData(event.currentTarget);
            topic.mutate(String(fields.get("topic")));
          }}
        >
          <input
            name="topic"
            aria-label="Topic"
            placeholder="how to hire developers"
            minLength={3}
            maxLength={100}
            required
            className={INPUT}
          />
          <button
            type="submit"
            disabled={topic.isPending}
            className="btn btn-primary"
          >
            {topic.isPending ? (
              <Loader2 className="animate-spin" aria-hidden="true" />
            ) : null}
            {topic.isPending ? "Searching" : "Search"}
          </button>
        </form>
        <FormError>{topic.error?.message ?? null}</FormError>
        {data.suggested_topics.length ? (
          <div className="flex flex-wrap gap-2">
            {data.suggested_topics.map((text) => (
              <button
                key={text}
                type="button"
                disabled={topic.isPending}
                onClick={() => topic.mutate(text)}
                className="btn btn-plain h-8! px-3! text-[13px]! font-normal!"
              >
                <Plus aria-hidden="true" />
                {text}
              </button>
            ))}
          </div>
        ) : null}
        <Rows
          rows={data.topics.map((t) => ({
            id: `topics/${t.id}`,
            name: t.text,
            note: t.problem || found(t.outliers),
            bad: Boolean(t.problem),
          }))}
          onRemove={remove.mutate}
        />
      </section>

      <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-6">
        <div>
          <h2 className="font-semibold">Channels</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Optional. Add a competitor, or anyone your buyers already watch.
          </p>
        </div>
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const target = event.currentTarget;
            channel.mutate(String(new FormData(target).get("channel")), {
              onSuccess: () => target.reset(),
            });
          }}
        >
          <input
            name="channel"
            aria-label="Channel"
            placeholder="youtube.com/@name"
            autoCapitalize="none"
            minLength={2}
            maxLength={300}
            required
            className={INPUT}
          />
          <button
            type="submit"
            disabled={channel.isPending}
            className="btn btn-plain"
          >
            {channel.isPending ? "Reading" : "Add"}
          </button>
        </form>
        <FormError>{channel.error?.message ?? null}</FormError>
        <Rows
          rows={data.channels.map((c) => ({
            id: `channels/${c.id}`,
            name: c.title,
            href: c.url,
            note: c.problem || found(c.outliers),
            bad: Boolean(c.problem),
          }))}
          onRemove={remove.mutate}
        />
      </section>
    </>
  );
}

export function Rows({
  rows,
  onRemove,
}: {
  rows: {
    id: string;
    name: string;
    href?: string;
    note: string;
    bad: boolean;
  }[];
  onRemove: (id: string) => void;
}) {
  if (!rows.length) return null;
  return (
    <ul className="divide-y border-t">
      {rows.map((row) => (
        <li key={row.id} className="flex items-center gap-3 py-2 text-sm">
          <span className="min-w-0 flex-1">
            {row.href ? (
              <a
                href={row.href}
                target="_blank"
                rel="noreferrer"
                className="font-medium hover:text-primary"
              >
                {row.name}
              </a>
            ) : (
              <span className="font-medium">{row.name}</span>
            )}
            <span
              className={`block text-[13px] ${row.bad ? "text-warning" : "text-muted-foreground"}`}
            >
              {row.note}
            </span>
          </span>
          <button
            type="button"
            aria-label={`Remove ${row.name}`}
            onClick={() => onRemove(row.id)}
            className="grid size-8 shrink-0 place-items-center rounded-full text-muted-foreground hover:bg-muted hover:text-foreground"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </li>
      ))}
    </ul>
  );
}
