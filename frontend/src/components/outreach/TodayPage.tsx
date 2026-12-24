"use client";

import {
  ArrowRight,
  CalendarClock,
  Lightbulb,
  Loader2,
  MessagesSquare,
  SquarePlay,
} from "lucide-react";
import Link from "next/link";
import type { ComponentType, ReactNode } from "react";

import { AddPerson } from "@/components/outreach/AddPerson";
import { Outcomes } from "@/components/outreach/Outcomes";
import {
  AskBuyers,
  ConfirmAudiences,
  Describe,
  Reading,
} from "@/components/outreach/Setup";
import { titleOf } from "@/components/outreach/text";
import { Avatar } from "@/components/shell/Avatar";
import { PageHeader } from "@/components/shell/PageHeader";
import { XMark } from "@/components/x/XMark";
import type { Item, Today, Workspace } from "@/lib/api";
import { useToday, useWorkspace } from "@/lib/query";

export function TodayPage({ workspaceKey }: { workspaceKey: string }) {
  const { data: workspace } = useWorkspace(workspaceKey);
  const today = useToday(workspaceKey, workspace?.reading !== "done");
  if (!workspace) return null;
  if (workspace.reading === "reading") return <Reading workspace={workspace} />;
  if (workspace.reading === "ask") return <Describe workspace={workspace} />;
  const hidden = workspace.hidden_pages;
  return (
    <>
      <PageHeader title="Today" description={summary(workspace, today.data)}>
        <div className="flex flex-wrap items-center gap-1 sm:ml-auto">
          <Waiting
            count={today.data?.to_approve}
            what="email"
            after="to approve"
            icon={CalendarClock}
            href={`/w/${workspaceKey}/outreach?tab=scheduled`}
          />
          <Waiting
            count={hidden.includes("reddit") ? 0 : today.data?.reddit_posts}
            what="Reddit post"
            icon={MessagesSquare}
            href={`/w/${workspaceKey}/reddit`}
          />
          <Waiting
            count={hidden.includes("x") ? 0 : today.data?.x_posts}
            what="X post"
            icon={XMark}
            href={`/w/${workspaceKey}/x`}
          />
          {hidden.includes("youtube") ? null : today.data?.ideas ? (
            <Waiting
              count={today.data.ideas}
              what="video idea"
              icon={Lightbulb}
              href={`/w/${workspaceKey}/youtube?tab=ideas`}
            />
          ) : (
            <Waiting
              count={today.data?.videos}
              what="video"
              icon={SquarePlay}
              href={`/w/${workspaceKey}/youtube`}
            />
          )}
          {today.data?.finding ? (
            <span className="flex items-center gap-2 px-3 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              Finding videos and posts
            </span>
          ) : null}
        </div>
        <AddPerson workspaceKey={workspaceKey} plain />
      </PageHeader>
      <ConfirmAudiences workspace={workspace} />
      {today.data ? (
        today.data.items.length ? (
          <People workspaceKey={workspaceKey} today={today.data} />
        ) : !workspace.audiences.length ? (
          <AskBuyers workspace={workspace} />
        ) : today.data.sent_this_week ? (
          <Empty title="That's everyone for today">
            Add a company you'd like to write to, or come back tomorrow.
          </Empty>
        ) : (
          <Empty title="Nobody here yet">
            We don't know anyone who clearly fits. Add a company you'd like to
            sell to, and we'll find who to write to.
          </Empty>
        )
      ) : null}
      {today.data ? <Outcomes today={today.data} /> : null}
    </>
  );
}

const SHOWN = 5;

/** Who is waiting. The writing and sending happens under Outreach. */
function People({
  workspaceKey,
  today,
}: {
  workspaceKey: string;
  today: Today;
}) {
  const again = today.items.filter((item) => item.follow_up_due);
  const first = today.items.filter((item) => !item.follow_up_due);
  return (
    <div className="grid content-start gap-4 p-4 md:grid-cols-2 md:p-6">
      {again.length ? (
        <Group
          workspaceKey={workspaceKey}
          tab="follow_up"
          title={`${today.follow_ups} to follow up`}
          items={again}
        />
      ) : null}
      {first.length ? (
        <Group
          workspaceKey={workspaceKey}
          tab="waiting"
          title={`${Math.max(today.waiting + today.leads, first.length)} to write to`}
          items={first}
        />
      ) : null}
    </div>
  );
}

function Group({
  workspaceKey,
  tab,
  title,
  items,
}: {
  workspaceKey: string;
  tab: "waiting" | "follow_up";
  title: string;
  items: Item[];
}) {
  const href = `/w/${workspaceKey}/outreach?tab=${tab}`;
  return (
    <section className="shadow-card rounded-2xl bg-card p-2">
      <h2 className="flex items-center justify-between px-3 pt-2 pb-1 text-sm font-semibold">
        <span>{title}</span>
        <Link href={href} className="font-normal text-primary hover:underline">
          Open all
        </Link>
      </h2>
      <ul>
        {items.slice(0, SHOWN).map((item) => (
          <li key={item.id}>
            <Link
              href={`${href}&person=${item.id}`}
              className="flex items-center gap-3 rounded-xl px-3 py-2.5 transition-colors hover:bg-foreground/[0.035]"
            >
              <Avatar name={titleOf(item)} size={34} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold">
                  {titleOf(item)}
                </span>
                <span className="block truncate text-[13px] text-muted-foreground">
                  {item.subject ||
                    [item.role, item.company].filter(Boolean).join(", ") ||
                    item.about ||
                    item.domain}
                </span>
              </span>
              <ArrowRight
                className="size-4 shrink-0 text-muted-foreground"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** What waits on another page. */
function Waiting({
  count,
  what,
  after,
  icon: Icon,
  href,
}: {
  count?: number;
  what: string;
  after?: string;
  icon: ComponentType<{ className?: string }>;
  href: string;
}) {
  if (!count) return null;
  return (
    <Link href={href} className="btn btn-quiet px-3!">
      <Icon aria-hidden="true" />
      {count} {what}
      {count === 1 ? "" : "s"}
      {after ? ` ${after}` : ""}
    </Link>
  );
}

function summary(workspace: Workspace, today?: Today) {
  if (!today) return "\u00a0";
  if (today.follow_ups)
    return today.follow_ups === 1
      ? "1 person hasn't answered. Write to them again."
      : `${today.follow_ups} people haven't answered. Write to them again.`;
  if (today.sent_this_week)
    return `${today.sent_this_week} sent and ${today.replied_this_week} replied this week`;
  return today.items.some((item) => item.is_sample)
    ? `Picked for ${workspace.website || workspace.name}`
    : "Write to a few people a day";
}

export function Empty({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="m-auto max-w-sm px-6 py-16 text-center">
      <p className="text-lg font-bold tracking-tight">{title}</p>
      <p className="mt-1.5 text-sm text-muted-foreground">{children}</p>
    </div>
  );
}
