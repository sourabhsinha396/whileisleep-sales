"use client";

import { Check, ChevronDown, Loader2 } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useState } from "react";

import { Connect } from "@/components/agent/Connect";
import { Describe, Reading } from "@/components/outreach/Setup";
import type { Step, Workspace } from "@/lib/api";
import {
  useSaveWorkspace,
  useSteps,
  useTick,
  useToday,
  useWorkspace,
} from "@/lib/query";
import { cn } from "@/lib/utils";
import { progress, TEXTS } from "./steps";

/** Where a new workspace lands: what to do first, one step open at a time. */
export function StartPage({ workspaceKey }: { workspaceKey: string }) {
  const { data: workspace } = useWorkspace(workspaceKey);
  const steps = useSteps(workspaceKey, true);
  const [chosen, setChosen] = useState<string>();
  if (!workspace) return null;
  if (workspace.reading === "reading") return <Reading workspace={workspace} />;
  if (workspace.reading === "ask") return <Describe workspace={workspace} />;
  if (!steps.data) return null;
  const { essential, optional, done, next, finished } = progress(steps.data);
  const open =
    essential.find((step) => step.key === chosen && !step.done) ?? next;
  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-10 md:px-8 md:py-14">
      <h1 className="text-[28px] leading-tight font-bold tracking-tight">
        {finished
          ? "You know your way around"
          : `Find customers for ${workspace.name}`}
      </h1>
      <p className="mt-1.5 text-muted-foreground">
        {finished
          ? "Come back to Today for who to write to next."
          : `${done} of ${essential.length} done`}
      </p>
      <Found workspaceKey={workspaceKey} hidden={workspace.hidden_pages} />
      <ol className="shadow-card mt-6 rounded-2xl bg-card p-2">
        {essential.map((step, i) => (
          <Row
            key={step.key}
            workspace={workspace}
            step={step}
            number={i + 1}
            open={step === open}
            onOpen={() => setChosen(step.key)}
          />
        ))}
      </ol>
      {finished ? (
        <Link
          href={`/w/${workspaceKey}/today`}
          className="btn btn-primary mt-6"
        >
          Go to Today
        </Link>
      ) : null}
      {optional.length ? (
        <Optional workspaceKey={workspaceKey} steps={optional} />
      ) : null}
    </div>
  );
}

/** What is already there for them, on the pages they haven't seen yet. */
function Found({
  workspaceKey,
  hidden,
}: {
  workspaceKey: string;
  hidden: string[];
}) {
  const { data } = useToday(workspaceKey, false);
  if (!data) return null;
  const found = [
    {
      count: data.items.length + data.leads,
      what: "person",
      many: "people",
      page: data.items.length ? "today" : "outreach",
    },
    { count: data.videos, what: "video", page: "youtube" },
    { count: data.reddit_posts, what: "Reddit post", page: "reddit" },
    { count: data.x_posts, what: "X post", page: "x" },
  ].filter((row) => row.count && !hidden.includes(row.page));
  if (!found.length && !data.finding) return null;
  return (
    <p className="mt-5 flex flex-wrap items-center gap-2 text-sm">
      <span className="text-muted-foreground">Found for you:</span>
      {found.map(({ count, what, many, page }) => (
        <Link
          key={page}
          href={`/w/${workspaceKey}/${page}`}
          className="rounded-full bg-primary-soft px-3 py-1 font-medium text-primary hover:underline"
        >
          {count} {count === 1 ? what : (many ?? `${what}s`)}
        </Link>
      ))}
      {data.finding ? (
        <span className="flex items-center gap-1.5 text-muted-foreground">
          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
          Still looking
        </span>
      ) : null}
    </p>
  );
}

function Row({
  workspace,
  step,
  number,
  open,
  onOpen,
}: {
  workspace: Workspace;
  step: Step;
  number: number;
  open: boolean;
  onOpen: () => void;
}) {
  const tick = useTick(workspace.key);
  const { title, about } = TEXTS[step.key];
  const today = useToday(workspace.key, false);
  const nobody =
    step.key === "email" && today.data?.items.length === 0 && !today.data.leads;
  const noReddit =
    step.key === "reply" && workspace.hidden_pages.includes("reddit");
  return (
    <li
      aria-current={open ? "step" : undefined}
      className={cn("flex gap-3.5 rounded-xl p-3.5", open && "bg-muted/60")}
    >
      <span
        className={cn(
          "grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold",
          step.done
            ? "bg-success-soft text-success"
            : open
              ? "bg-primary text-white dark:text-background"
              : "border text-muted-foreground",
        )}
      >
        {step.done ? (
          <Check className="size-4" strokeWidth={3} aria-label="Done" />
        ) : (
          number
        )}
      </span>
      <div className="min-w-0 flex-1 pt-0.5">
        {step.done || open ? (
          <h2
            className={cn(
              "text-[15px] font-semibold",
              step.done && "font-medium text-muted-foreground",
            )}
          >
            {title}
          </h2>
        ) : (
          <button
            type="button"
            onClick={onOpen}
            className="w-full text-left text-[15px] font-medium hover:text-primary"
          >
            {title}
          </button>
        )}
        {open ? (
          <>
            <p className="mt-1 text-sm text-muted-foreground">
              {step.key === "buyers" && !workspace.audiences.length
                ? "Add the kind of company or person who buys this."
                : nobody
                  ? "Name a company you'd like to sell to, and we'll find who to write to."
                  : about}
            </p>
            {step.key === "buyers" ? (
              <Buyers workspace={workspace} />
            ) : step.key === "agent" ? (
              <div className="mt-4">
                <Connect workspaceKey={workspace.key} />
                <button
                  type="button"
                  disabled={tick.isPending}
                  onClick={() => tick.mutate({ step: "agent", done: true })}
                  className="btn btn-quiet mt-3 -ml-3"
                >
                  I'll do this later
                </button>
              </div>
            ) : (
              <Actions>
                <Go
                  workspaceKey={workspace.key}
                  step={step.key}
                  page={noReddit ? "x" : undefined}
                  words={
                    nobody
                      ? "Add a company"
                      : noReddit
                        ? "See X posts"
                        : undefined
                  }
                  // Looking at them is all this step asks.
                  onClick={
                    step.key === "email" && !nobody
                      ? () => tick.mutate({ step: "email", done: true })
                      : undefined
                  }
                  primary
                />
                {step.key === "reply" &&
                !noReddit &&
                !workspace.hidden_pages.includes("x") ? (
                  <Link
                    href={`/w/${workspace.key}/x`}
                    className="btn btn-plain"
                  >
                    See X posts
                  </Link>
                ) : null}
                <button
                  type="button"
                  disabled={tick.isPending}
                  onClick={() => tick.mutate({ step: step.key, done: true })}
                  className="btn btn-quiet"
                >
                  Mark as done
                </button>
              </Actions>
            )}
          </>
        ) : null}
      </div>
      {step.done && !step.seen ? (
        <button
          type="button"
          disabled={tick.isPending}
          onClick={() => tick.mutate({ step: step.key, done: false })}
          className="self-start pt-0.5 text-[13px] text-muted-foreground hover:text-foreground"
        >
          Undo
        </button>
      ) : null}
    </li>
  );
}

const Actions = ({ children }: { children: ReactNode }) => (
  <div className="mt-4 flex flex-wrap items-center gap-1.5">{children}</div>
);

function Go({
  workspaceKey,
  step,
  page = TEXTS[step].page,
  words = TEXTS[step].action,
  primary,
  onClick,
}: {
  workspaceKey: string;
  step: string;
  page?: string;
  words?: string;
  onClick?: () => void;
  primary?: boolean;
}) {
  return (
    <Link
      href={`/w/${workspaceKey}/${page}`}
      onClick={onClick}
      className={`btn ${primary ? "btn-primary" : "btn-plain"}`}
    >
      {words}
    </Link>
  );
}

/** Answered right here, without going anywhere. */
function Buyers({ workspace }: { workspace: Workspace }) {
  const save = useSaveWorkspace(workspace.key);
  const page = `/w/${workspace.key}/${TEXTS.buyers.page}`;
  if (!workspace.audiences.length)
    return (
      <Actions>
        <Link href={page} className="btn btn-primary">
          Add your buyers
        </Link>
      </Actions>
    );
  return (
    <>
      <ul className="mt-3 flex flex-wrap gap-1.5">
        {workspace.audiences.map((audience) => (
          <li
            key={audience.id}
            className="rounded-full bg-primary-soft px-3 py-1 text-[13px]"
          >
            {audience.name}
          </li>
        ))}
      </ul>
      <Actions>
        <button
          type="button"
          disabled={save.isPending}
          onClick={() => save.mutate({ audiences_confirmed: true })}
          className="btn btn-primary"
        >
          {TEXTS.buyers.action}
        </button>
        <Link href={page} className="btn btn-quiet">
          Change them
        </Link>
      </Actions>
    </>
  );
}

function Optional({
  workspaceKey,
  steps,
}: {
  workspaceKey: string;
  steps: Step[];
}) {
  const [open, setOpen] = useState(false);
  const left = steps.filter((step) => !step.done).length;
  return (
    <section className="mt-6">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex w-full items-center gap-2 px-2 py-1 text-left text-sm"
      >
        <span className="font-semibold">Optional</span>
        <span className="text-muted-foreground">
          {left ? `${left} for later` : "All done"}
        </span>
        <ChevronDown
          className={cn(
            "ml-auto size-4 text-muted-foreground transition-transform",
            open && "rotate-180",
          )}
          aria-hidden="true"
        />
      </button>
      {open ? (
        <ul className="shadow-card mt-2 divide-y rounded-2xl bg-card px-4">
          {steps.map((step) => (
            <li key={step.key} className="flex items-center gap-3 py-3">
              <div className="min-w-0 flex-1 text-sm">
                <p className="font-medium">{TEXTS[step.key].title}</p>
                <p className="text-muted-foreground">{TEXTS[step.key].about}</p>
              </div>
              {step.done ? (
                <Check className="size-5 text-success" aria-label="Done" />
              ) : (
                <Go workspaceKey={workspaceKey} step={step.key} />
              )}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
