"use client";

import { ChevronDown, Pause } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Empty } from "@/components/outreach/TodayPage";
import { Avatar } from "@/components/shell/Avatar";
import { call, type Send, type Sending } from "@/lib/api";
import { useChange, useSchedule } from "@/lib/query";
import { dayName, timeOf, whenOf } from "@/lib/when";

const emailOf = ({ item, kind, subject, body }: Send) => ({
  item,
  subject: kind === "first" ? subject : "",
  body,
});

/** What waits for a yes, what has a time, and what went wrong. */
export function Schedule({
  workspaceKey,
  data,
}: {
  workspaceKey: string;
  data: Sending;
}) {
  const schedule = useSchedule(workspaceKey);
  const remove = useChange(workspaceKey, (id: number) =>
    call("DELETE", `/workspaces/${workspaceKey}/sending/${id}`),
  );
  const { mailbox, proposed, planned } = data;
  const setup = `/w/${workspaceKey}/outreach?tab=autopilot`;
  if (!mailbox)
    return (
      <Empty title="We can send these for you">
        Connect your Gmail, and emails go out from your own address, spread over
        the day.
        <Link href={setup} className="btn btn-primary mx-auto mt-5 w-fit">
          Connect Gmail
        </Link>
      </Empty>
    );
  const failed = data.recent.filter(
    (send) => send.status === "failed" || send.status === "cancelled",
  );
  if (!proposed.length && !planned.length && !failed.length)
    return (
      <Empty title="Nothing scheduled">
        Press Send on an email, or ask your agent to schedule some.
      </Empty>
    );
  const days = Map.groupBy(planned, (send) =>
    send.send_at ? dayName(send.send_at) : "soon",
  );
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 p-5 md:p-8">
      {mailbox.paused ? (
        <p className="flex flex-wrap items-center gap-2 rounded-xl bg-primary-soft px-4 py-3 text-sm">
          <Pause className="size-4 shrink-0" aria-hidden="true" />
          {mailbox.problem || "Sending is paused."}
          <Link href={setup} className="font-medium text-primary">
            Open Autopilot
          </Link>
        </p>
      ) : null}

      {proposed.length ? (
        <Part
          title="Your agent wants to send these"
          action={
            proposed.length > 1 ? (
              <button
                type="button"
                disabled={schedule.isPending}
                onClick={() => schedule.mutate(proposed.map(emailOf))}
                className="btn btn-primary"
              >
                Approve all {proposed.length}
              </button>
            ) : null
          }
        >
          {proposed.map((send) => (
            <Row
              key={send.id}
              send={send}
              open
              when={
                send.not_before
                  ? `Not before ${whenOf(send.not_before)}`
                  : undefined
              }
            >
              <button
                type="button"
                disabled={schedule.isPending}
                onClick={() =>
                  schedule.mutate([
                    {
                      ...emailOf(send),
                      nobody_answered: send.kind === "follow_up",
                    },
                  ])
                }
                className="btn btn-plain"
              >
                {send.kind === "follow_up"
                  ? "Nobody answered, approve"
                  : "Approve"}
              </button>
              <button
                type="button"
                disabled={remove.isPending}
                onClick={() => remove.mutate(send.id)}
                className="btn btn-quiet"
              >
                Don't send
              </button>
            </Row>
          ))}
        </Part>
      ) : null}

      {[...days].map(([day, sends]) => (
        <Part key={day} title={day[0].toUpperCase() + day.slice(1)}>
          {sends.map((send) => (
            <Row
              key={send.id}
              send={send}
              when={
                send.status === "sending"
                  ? "Sending now"
                  : send.send_at
                    ? timeOf(send.send_at)
                    : undefined
              }
            >
              {send.status === "planned" ? (
                <button
                  type="button"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(send.id)}
                  className="btn btn-quiet"
                >
                  Take off
                </button>
              ) : null}
            </Row>
          ))}
        </Part>
      ))}

      {failed.length ? (
        <Part title="Not sent">
          {failed.map((send) => (
            <Row key={send.id} send={send} note={send.note} />
          ))}
        </Part>
      ) : null}
    </div>
  );
}

function Part({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section>
      <div className="mb-3 flex min-h-9 items-center justify-between gap-3">
        <h2 className="font-semibold">{title}</h2>
        {action}
      </div>
      <ul className="shadow-card divide-y rounded-2xl bg-card">{children}</ul>
    </section>
  );
}

function Row({
  send,
  when,
  note,
  open,
  children,
}: {
  send: Send;
  when?: string;
  note?: string;
  open?: boolean;
  children?: ReactNode;
}) {
  const name = send.name || send.company || send.email;
  return (
    <li className="px-5 py-4">
      <details open={open} className="group">
        <summary className="flex cursor-pointer list-none items-center gap-3">
          <Avatar name={name} size={34} />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold">{name}</span>
            <span className="block truncate text-[13px] text-muted-foreground">
              {note ||
                (send.kind === "follow_up"
                  ? `Follow-up: ${send.subject}`
                  : send.subject)}
            </span>
          </span>
          {when ? (
            <span className="shrink-0 text-[13px] text-muted-foreground tabular-nums">
              {when}
            </span>
          ) : null}
          <ChevronDown
            className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
        </summary>
        <div className="mt-3 text-sm leading-relaxed sm:pl-[46px]">
          <p className="text-[13px] text-muted-foreground">To {send.email}</p>
          <p className="mt-2 whitespace-pre-line">{send.body}</p>
          {children ? <div className="mt-4 flex gap-1">{children}</div> : null}
        </div>
      </details>
    </li>
  );
}
