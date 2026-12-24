"use client";

import {
  Archive,
  Ban,
  CalendarClock,
  Download,
  PenLine,
  Plane,
  Repeat,
  Send,
} from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { ReactNode } from "react";

import { AddPerson } from "@/components/outreach/AddPerson";
import { Blocked } from "@/components/outreach/Blocked";
import { FindPeople } from "@/components/outreach/FindPeople";
import { Queue } from "@/components/outreach/Queue";
import { Empty } from "@/components/outreach/TodayPage";
import { Schedule } from "@/components/sending/Schedule";
import { SendingSetup } from "@/components/sending/SendingSetup";
import { MonthUse } from "@/components/shell/MonthUse";
import { PageHeader } from "@/components/shell/PageHeader";
import { SideTabs } from "@/components/shell/SideTabs";
import { useTab } from "@/components/shell/useTab";
import type { View } from "@/lib/api";
import { useOutreach, useSending, useToday, useWorkspace } from "@/lib/query";

const TABS = [
  "waiting",
  "follow_up",
  "scheduled",
  "sent",
  "autopilot",
  "discarded",
  "blocked",
] as const;

const EMPTY: Record<View, ReactNode> = {
  waiting: (
    <Empty title="Nobody to write to">
      Find people who match who you sell to, or add a company's website.
    </Empty>
  ),
  follow_up: (
    <Empty title="Nobody to follow up with">
      If someone doesn't answer, they come back here 4 days later, and once more
      a week after that.
    </Empty>
  ),
  sent: (
    <Empty title="Nothing sent yet">
      What we send for you, and what you mark as sent, waits here for an answer.
    </Empty>
  ),
  discarded: (
    <Empty title="Nobody discarded">
      People you skip, and those who said no, end up here.
    </Empty>
  ),
};

export function OutreachPage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  const person = Number(useSearchParams().get("person")) || undefined;
  const own = tab === "blocked" || tab === "scheduled" || tab === "autopilot";
  const view = own ? "waiting" : tab;
  const { data } = useOutreach(workspaceKey, view);
  const { data: workspace } = useWorkspace(workspaceKey);
  const today = useToday(workspaceKey, false);
  const { data: sending } = useSending(workspaceKey);
  const counts = data?.counts;
  const titles = {
    waiting: "To write",
    follow_up: "Follow up",
    scheduled: "Scheduled",
    sent: "Sent",
    discarded: "Discarded",
    blocked: "Do not contact",
    autopilot: "Autopilot",
  };
  return (
    <SideTabs
      title="Outreach"
      value={tab}
      onValueChange={setTab}
      tabs={[
        {
          value: "waiting",
          label: titles.waiting,
          icon: PenLine,
          count: counts?.waiting,
        },
        {
          value: "follow_up",
          label: titles.follow_up,
          icon: Repeat,
          count: counts?.follow_up,
        },
        {
          value: "scheduled",
          label: titles.scheduled,
          icon: CalendarClock,
          count: sending?.mailbox
            ? sending.proposed.length + sending.planned.length
            : undefined,
        },
        { value: "sent", label: titles.sent, icon: Send, count: counts?.sent },
        { value: "autopilot", label: titles.autopilot, icon: Plane },
        {
          value: "discarded",
          label: titles.discarded,
          icon: Archive,
          count: counts?.discarded,
          low: true,
        },
        { value: "blocked", label: titles.blocked, icon: Ban, low: true },
      ]}
    >
      <PageHeader title={titles[tab]}>
        {own ? null : (
          <>
            {data ? <MonthUse month={data.month} /> : null}
            <FindPeople
              workspaceKey={workspaceKey}
              data={data}
              audiences={(workspace?.audiences ?? []).filter((a) => a.for_work)}
            />
            <AddPerson
              workspaceKey={workspaceKey}
              onAdded={() => setTab("waiting")}
            />
            <a
              href={`/api/workspaces/${workspaceKey}/outreach/export`}
              download="people.csv"
              title="Everyone in this product, as a file for a spreadsheet"
              className="btn btn-quiet"
            >
              <Download aria-hidden="true" />
              Export
            </a>
          </>
        )}
      </PageHeader>
      {tab === "waiting" && data?.people_note && !data.finding_people ? (
        <p
          role="status"
          className="border-b px-6 py-3 text-[13px] text-muted-foreground"
        >
          {data.people_note}{" "}
          <Link
            href={`/w/${workspaceKey}/product`}
            className="text-primary hover:underline"
          >
            Change who you sell to
          </Link>
        </p>
      ) : null}
      {tab === "blocked" ? (
        <Blocked workspaceKey={workspaceKey} />
      ) : tab === "scheduled" || tab === "autopilot" ? (
        sending ? (
          tab === "autopilot" ? (
            <SendingSetup workspaceKey={workspaceKey} data={sending} />
          ) : (
            <Schedule workspaceKey={workspaceKey} data={sending} />
          )
        ) : null
      ) : data && today.data && workspace ? (
        <Queue
          key={view}
          openId={person}
          workspaceKey={workspaceKey}
          items={data.items}
          footer={today.data.footer}
          hasAddress={Boolean(workspace.postal_address)}
          empty={EMPTY[view]}
        />
      ) : null}
    </SideTabs>
  );
}
