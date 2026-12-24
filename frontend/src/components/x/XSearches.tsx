"use client";

import { useRef } from "react";
import { toast } from "sonner";

import { FormError } from "@/components/shell/fields";
import { INPUT, Rows } from "@/components/youtube/Searches";
import { call, type XPage, type XSearch } from "@/lib/api";
import { useChange } from "@/lib/query";

const KINDS = [
  {
    kind: "topic",
    path: "topics",
    title: "Topics",
    about:
      "Two or three words your buyers would use. We find this week's liked posts that have all of them, and keep those worth a reply.",
    label: "Topic",
    placeholder: "hiring developers",
    minLength: 3,
  },
  {
    kind: "account",
    path: "accounts",
    title: "Accounts",
    about:
      "People your buyers read. We compare their 20 latest posts and keep those with at least twice their usual views. Part of the paid plan, where each look counts as 2 searches.",
    label: "Account",
    placeholder: "x.com/name",
    minLength: 2,
  },
] as const;

const found = (n: number) =>
  n ? `${n} post${n === 1 ? "" : "s"}` : "No posts yet";

export function XSearches({
  workspaceKey,
  data,
}: {
  workspaceKey: string;
  data: XPage;
}) {
  return KINDS.map((kind) => (
    <Section
      key={kind.kind}
      workspaceKey={workspaceKey}
      searches={data.searches.filter((s) => s.kind === kind.kind)}
      {...kind}
    />
  ));
}

function Section({
  workspaceKey,
  searches,
  kind,
  path,
  title,
  about,
  label,
  placeholder,
  minLength,
}: (typeof KINDS)[number] & { workspaceKey: string; searches: XSearch[] }) {
  const base = `/workspaces/${workspaceKey}/x`;
  const form = useRef<HTMLFormElement>(null);
  const add = useChange(workspaceKey, async (text: string) => {
    const made = await call<{ found: number }>("POST", `${base}/${path}`, {
      [kind]: text,
    });
    toast.success(`${found(made.found)} from ${text}`);
    form.current?.reset();
  });
  const remove = useChange(workspaceKey, (id: string) =>
    call("DELETE", `${base}/searches/${id}`),
  );
  return (
    <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-6">
      <div>
        <h2 className="font-semibold">{title}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{about}</p>
      </div>
      <form
        ref={form}
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate(String(new FormData(event.currentTarget).get("text")));
        }}
      >
        <input
          name="text"
          aria-label={label}
          placeholder={placeholder}
          autoCapitalize="none"
          minLength={minLength}
          maxLength={100}
          required
          className={INPUT}
        />
        <button
          type="submit"
          disabled={add.isPending}
          className="btn btn-primary"
        >
          {add.isPending ? "Looking" : "Look"}
        </button>
      </form>
      <FormError>{add.error?.message ?? null}</FormError>
      <Rows
        rows={searches.map((search) => ({
          id: String(search.id),
          name: search.author || search.text,
          href: kind === "account" ? `https://x.com/${search.text}` : undefined,
          note: search.problem || found(search.found),
          bad: Boolean(search.problem),
        }))}
        onRemove={remove.mutate}
      />
    </section>
  );
}
