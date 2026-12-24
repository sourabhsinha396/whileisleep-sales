"use client";

import { X } from "lucide-react";

import { call } from "@/lib/api";
import { useBlocked, useChange } from "@/lib/query";

export function Blocked({ workspaceKey }: { workspaceKey: string }) {
  const path = `/workspaces/${workspaceKey}/do-not-contact`;
  const { data } = useBlocked(workspaceKey);
  const add = useChange(workspaceKey, (value: string) =>
    call("POST", path, { value }),
  );
  const remove = useChange(workspaceKey, (id: number) =>
    call("DELETE", `${path}/${id}`),
  );
  return (
    <div className="flex w-full max-w-2xl flex-col gap-4 p-4 md:p-6">
      <p className="text-sm text-muted-foreground">
        We never suggest these people or let you add them. Anyone you mark as
        not interested is added for you.
      </p>
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          add.mutate(String(new FormData(form).get("value")), {
            onSuccess: () => form.reset(),
          });
        }}
      >
        <input
          name="value"
          aria-label="Email or website"
          placeholder="name@company.com, or company.com for everyone there"
          minLength={3}
          maxLength={254}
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
      {data?.length ? (
        <ul className="shadow-card divide-y rounded-2xl bg-card">
          {data.map((entry) => (
            <li
              key={entry.id}
              className="flex items-center justify-between py-2 pr-2 pl-5 text-sm"
            >
              {entry.value}
              <button
                type="button"
                aria-label={`Remove ${entry.value}`}
                onClick={() => remove.mutate(entry.id)}
                className="grid size-8 place-items-center rounded-full text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <X className="size-4" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
