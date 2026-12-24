"use client";

import { X } from "lucide-react";

import { FormError } from "@/components/shell/fields";
import { call, type Reddit, type Subreddit } from "@/lib/api";
import { useChange } from "@/lib/query";

export function Subreddits({
  workspaceKey,
  data,
}: {
  workspaceKey: string;
  data: Reddit;
}) {
  const path = `/workspaces/${workspaceKey}/reddit/subreddits`;
  const add = useChange(workspaceKey, (subreddit: string) =>
    call("POST", path, { subreddit }),
  );
  const full = data.subreddits.length >= data.most_subreddits;
  return (
    <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-6">
      <p className="text-sm text-muted-foreground">
        {full
          ? `You have all ${data.most_subreddits}. Remove one to add another.`
          : `Up to ${data.most_subreddits}. Leave this empty and we choose them for you.`}
      </p>
      {full ? null : (
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const target = event.currentTarget;
            add.mutate(String(new FormData(target).get("subreddit")), {
              onSuccess: () => target.reset(),
            });
          }}
        >
          <input
            name="subreddit"
            aria-label="Subreddit"
            placeholder="r/SaaS"
            autoCapitalize="none"
            minLength={2}
            maxLength={200}
            required
            className="h-10 min-w-0 flex-1 rounded-lg border border-input bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-primary/15"
          />
          <button
            type="submit"
            disabled={add.isPending}
            className="btn btn-primary"
          >
            Add
          </button>
        </form>
      )}
      <FormError>{add.error?.message ?? null}</FormError>
      {data.subreddits.length ? (
        <ul className="divide-y border-t">
          {data.subreddits.map((subreddit) => (
            <Row
              key={subreddit.id}
              workspaceKey={workspaceKey}
              path={`${path}/${subreddit.id}`}
              subreddit={subreddit}
            />
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function Row({
  workspaceKey,
  path,
  subreddit,
}: {
  workspaceKey: string;
  path: string;
  subreddit: Subreddit;
}) {
  const { name } = subreddit;
  const remove = useChange(workspaceKey, () => call("DELETE", path));
  const save = useChange(workspaceKey, (rules: string) =>
    call("PUT", path, { rules }),
  );
  return (
    <li className="py-3 text-sm">
      <div className="flex items-center gap-3">
        <a
          href={`https://www.reddit.com/r/${name}`}
          target="_blank"
          rel="noreferrer"
          className="flex-1 font-medium hover:text-primary"
        >
          r/{name}
        </a>
        <button
          type="button"
          aria-label={`Remove r/${name}`}
          disabled={remove.isPending}
          onClick={() => remove.mutate(undefined)}
          className="grid size-8 shrink-0 place-items-center rounded-full text-muted-foreground hover:bg-muted hover:text-foreground"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>
      {subreddit.problem ? (
        <p className="text-[13px] text-warning">{subreddit.problem}</p>
      ) : null}
      <input
        aria-label={`Rules of r/${name}`}
        placeholder="Rules to follow, such as: no links, promotion only on Fridays"
        maxLength={500}
        defaultValue={subreddit.rules}
        onBlur={(event) => {
          if (event.target.value !== subreddit.rules)
            save.mutate(event.target.value);
        }}
        className="mt-1 h-9 w-full rounded-lg border border-transparent bg-muted px-3 text-[13px] outline-none focus:border-primary focus:bg-background"
      />
      <FormError>{save.error?.message ?? null}</FormError>
    </li>
  );
}
