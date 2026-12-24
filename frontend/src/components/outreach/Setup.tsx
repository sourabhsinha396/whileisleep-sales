"use client";

import { Check, Loader2, X } from "lucide-react";
import Link from "next/link";

import { Field, SubmitButton, TextArea } from "@/components/shell/fields";
import { call, type Workspace } from "@/lib/api";
import { useChange, useSaveWorkspace } from "@/lib/query";

export function Reading({ workspace }: { workspace: Workspace }) {
  const steps = [
    { label: "What you do", done: Boolean(workspace.about) },
    { label: "Who buys it", done: workspace.audiences.length > 0 },
    { label: "People who fit", done: false },
  ];
  const now = steps.findIndex((step) => !step.done);
  return (
    <section aria-live="polite" className="m-auto w-full max-w-md px-5 py-12">
      <h2 className="text-xl font-bold tracking-tight">
        {workspace.website ? `Reading ${workspace.website}` : "Finding people"}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        This usually takes about a minute.
      </p>
      <ul className="shadow-card mt-6 rounded-2xl bg-card p-2">
        {steps.map((step, i) => (
          <li
            key={step.label}
            className={`flex items-center gap-3 px-3 py-2.5 text-sm ${i > now ? "text-muted-foreground" : "font-medium"}`}
          >
            {step.done ? (
              <Check className="size-4 text-success" aria-label="Done" />
            ) : i === now ? (
              <Loader2
                className="size-4 animate-spin text-primary"
                aria-label="Working"
              />
            ) : (
              <span className="size-4" />
            )}
            {step.label}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Asked when there was no website to read. */
export function Describe({ workspace }: { workspace: Workspace }) {
  const describe = useChange(workspace.key, (answers: object) =>
    call<Workspace>("POST", `/workspaces/${workspace.key}/describe`, answers),
  );
  return (
    <form
      className="m-auto flex w-full max-w-md flex-col gap-5 px-5 py-12"
      onSubmit={(event) => {
        event.preventDefault();
        describe.mutate(
          Object.fromEntries(new FormData(event.currentTarget)) as object,
        );
      }}
    >
      <div>
        <h2 className="text-xl font-bold tracking-tight">
          Tell us what you sell
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {workspace.website
            ? `We couldn't read ${workspace.website}, so we need to ask.`
            : "Three short answers, and we'll look for people who fit."}
        </p>
      </div>
      <TextArea
        label="What do you sell?"
        name="sells"
        placeholder="An app that schedules shifts for restaurants"
        minLength={3}
        maxLength={1000}
        required
      />
      <Field
        label="Who buys it?"
        name="buyers"
        placeholder="Restaurant owners"
        minLength={3}
        maxLength={160}
        required
      />
      <Field
        label="Where are they?"
        name="where"
        placeholder="Anywhere"
        maxLength={300}
      />
      <SubmitButton busy={describe.isPending}>Find people</SubmitButton>
    </form>
  );
}

/** Shown when the website told us what they sell, but not to whom. */
export function AskBuyers({ workspace }: { workspace: Workspace }) {
  const save = useSaveWorkspace(workspace.key);
  const add = useChange(workspace.key, (name: string) =>
    call("POST", `/workspaces/${workspace.key}/audiences`, { name }),
  );
  return (
    <form
      className="m-auto flex w-full max-w-md flex-col gap-5 px-5 py-12"
      onSubmit={async (event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        // They told us themselves, so there is nothing left to confirm.
        await save.mutateAsync({ audiences_confirmed: true });
        add.mutate(String(data.get("buyers")));
      }}
    >
      <div>
        <h2 className="text-xl font-bold tracking-tight">
          Who buys {workspace.name}?
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          We'll show you people like that. You can add more groups later.
        </p>
      </div>
      <Field
        label="Your buyers"
        name="buyers"
        placeholder="Web design agencies"
        minLength={3}
        maxLength={160}
        required
      />
      <SubmitButton busy={add.isPending || save.isPending}>
        Find people
      </SubmitButton>
    </form>
  );
}

/** "We think you sell to these. Right?" */
export function ConfirmAudiences({ workspace }: { workspace: Workspace }) {
  const save = useSaveWorkspace(workspace.key);
  const remove = useChange(workspace.key, (id: number) =>
    call("DELETE", `/workspaces/${workspace.key}/audiences/${id}`),
  );
  if (workspace.audiences_confirmed || !workspace.audiences.length) return null;
  return (
    <section className="flex flex-wrap items-center gap-x-4 gap-y-3 border-b bg-card px-5 py-4 md:px-8">
      <h2 className="text-sm font-semibold">
        We think you sell to these. Right?
      </h2>
      <ul className="flex flex-wrap gap-1.5">
        {workspace.audiences.map((audience) => (
          <li
            key={audience.id}
            className="flex items-center gap-1 rounded-full bg-primary-soft py-1 pr-1 pl-3 text-[13px]"
          >
            {audience.name}
            <button
              type="button"
              aria-label={`Remove ${audience.name}`}
              disabled={remove.isPending}
              onClick={() => remove.mutate(audience.id)}
              className="grid size-6 place-items-center rounded-full text-muted-foreground hover:bg-foreground/10 hover:text-foreground"
            >
              <X className="size-3.5" aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
      <span className="ml-auto flex gap-1">
        <Link
          href={`/w/${workspace.key}/product?tab=audiences`}
          className="btn btn-quiet h-9!"
        >
          Change
        </Link>
        <button
          type="button"
          disabled={save.isPending}
          onClick={() => save.mutate({ audiences_confirmed: true })}
          className="btn btn-primary h-9!"
        >
          Looks right
        </button>
      </span>
    </section>
  );
}
