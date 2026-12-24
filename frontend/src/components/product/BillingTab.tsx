"use client";

import Link from "next/link";

import type { Plan, Report, UsageKind } from "@/lib/api";
import { useGoTo, useReport } from "@/lib/query";

/** Days and months come as dates without a time, so they're read as they are. */
const said = (date: string, format: Intl.DateTimeFormatOptions) =>
  new Date(date).toLocaleDateString("en", { ...format, timeZone: "UTC" });

const KINDS: {
  kind: UsageKind;
  name: string;
  takes: (prices: Report["prices"]) => string;
}[] = [
  {
    kind: "emails",
    name: "People and emails",
    takes: (p) =>
      `${p.people} to find people, ${p.companies} for who works at 5 companies, ${p.email} for an email we find, ${p.check} to check an address`,
  },
  {
    kind: "reddit",
    name: "Reddit",
    takes: (p) => `${p.subreddit} for each subreddit`,
  },
  {
    kind: "x",
    name: "X",
    takes: (p) => `${p.x_topic} for a topic, ${p.x_account} for an account`,
  },
  {
    kind: "youtube",
    name: "YouTube",
    takes: (p) => `${p.youtube} for each topic`,
  },
];

export function BillingTab({
  workspaceKey,
  plan,
}: {
  workspaceKey: string;
  plan: Plan;
}) {
  const { data } = useReport();
  const invoices = useGoTo(
    `/workspaces/${workspaceKey}/plan/manage?tab=billing`,
  );
  if (!data) return null;
  return (
    <>
      <Balance workspaceKey={workspaceKey} report={data} />
      {data.paid ? <Kinds report={data} /> : null}
      {data.earlier.length ? (
        <section className="shadow-card rounded-2xl bg-card p-6">
          <h2 className="font-semibold">Earlier months</h2>
          <ul className="mt-3 divide-y divide-border text-sm">
            {data.earlier.map(({ month, used }) => (
              <li key={month} className="flex justify-between gap-4 py-2.5">
                {said(month, { month: "long", year: "numeric" })}
                <span className="text-muted-foreground tabular-nums">
                  {used} credits
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {plan.available && plan.status ? (
        <section className="shadow-card flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-card p-6">
          <div>
            <h2 className="font-semibold">Invoices</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Dodo Payments keeps them, with your card.
            </p>
          </div>
          <button
            type="button"
            disabled={invoices.isPending}
            onClick={() => invoices.mutate(undefined)}
            className="btn btn-plain"
          >
            See invoices
          </button>
        </section>
      ) : null}
    </>
  );
}

function Balance({
  workspaceKey,
  report,
}: {
  workspaceKey: string;
  report: Report;
}) {
  const { used, limit, paid, resets_on } = report;
  const left = Math.max(0, limit - used);
  return (
    <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-semibold">
          {paid ? "Credits this month" : "Free credits"}
        </h2>
        <p className="text-sm text-muted-foreground tabular-nums">
          <span className="text-2xl font-bold text-foreground">{used}</span> of{" "}
          {limit} used
        </p>
      </div>
      <div
        role="progressbar"
        aria-label="Credits used"
        aria-valuenow={used}
        aria-valuemin={0}
        aria-valuemax={limit}
        className="h-2 overflow-hidden rounded-full bg-muted"
      >
        <div
          className={`h-full rounded-full ${left ? "bg-primary" : "bg-warning"}`}
          style={{ width: `${Math.min(100, (used / limit) * 100)}%` }}
        />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted-foreground">
        {resets_on ? (
          <p>
            {left} left. You get {limit} new ones on{" "}
            {said(resets_on, { month: "long", day: "numeric" })}.
          </p>
        ) : (
          <>
            <p>
              {left} left, for {report.prices.email} credits an email. The free
              plan gives them once.
            </p>
            <Link
              href={`/w/${workspaceKey}/settings?tab=plan`}
              className="btn btn-primary"
            >
              See the paid plans
            </Link>
          </>
        )}
      </div>
    </section>
  );
}

function Kinds({ report }: { report: Report }) {
  const used = new Map(report.kinds.map((row) => [row.kind, row.used]));
  return (
    <section className="shadow-card rounded-2xl bg-card p-6">
      <h2 className="font-semibold">What they went on</h2>
      <ul className="mt-3 divide-y divide-border text-sm">
        {KINDS.map(({ kind, name, takes }) => (
          <li
            key={kind}
            className="flex items-center justify-between gap-4 py-3"
          >
            <div>
              <p className="font-medium">{name}</p>
              <p className="text-[13px] text-muted-foreground">
                {takes(report.prices)}
              </p>
            </div>
            <span className="font-medium tabular-nums">
              {used.get(kind) ?? 0}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
