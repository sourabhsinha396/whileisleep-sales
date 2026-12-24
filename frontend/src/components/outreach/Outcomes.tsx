"use client";

import { useState } from "react";

import type { Today } from "@/lib/api";

const STEPS: [keyof Today["funnel"], string][] = [
  ["found", "People found"],
  ["emails", "Emails found"],
  ["sent", "Written to"],
  ["replied", "Replied"],
  ["meetings", "Meetings"],
];
// Checked for people who can't tell red from green, on both backgrounds.
const SENT = "bg-[#257de0] dark:bg-[#338ced]";
const REPLIED = "bg-[#f47230] dark:bg-[#e76624]";

const dayOf = (day: string) =>
  new Date(`${day}T12:00:00`).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });

/** What came of it so far, at the bottom of Today. */
export function Outcomes({ today }: { today: Today }) {
  const { funnel, days } = today;
  if (!funnel.found) return null;
  return (
    <section
      aria-label="So far"
      className="grid gap-4 border-t p-4 md:grid-cols-2 md:p-6"
    >
      <div className="shadow-card rounded-2xl bg-card p-5">
        <h2 className="text-sm font-semibold">So far</h2>
        <dl className="mt-3 space-y-2.5">
          {STEPS.filter(
            // Few cold emails end in a meeting, so that row waits for the first one.
            ([step]) => step !== "meetings" || funnel.meetings,
          ).map(([step, label]) => (
            <div key={step} className="text-sm">
              <div className="flex justify-between">
                <dt className="text-muted-foreground">{label}</dt>
                <dd className="font-semibold tabular-nums">{funnel[step]}</dd>
              </div>
              <div className="mt-1 h-2 rounded-full bg-muted">
                {funnel[step] ? (
                  <div
                    className={`h-2 min-w-2 rounded-full ${SENT}`}
                    style={{ width: `${(100 * funnel[step]) / funnel.found}%` }}
                  />
                ) : null}
              </div>
            </div>
          ))}
        </dl>
      </div>
      <Days days={days} />
    </section>
  );
}

function Days({ days }: { days: Today["days"] }) {
  const [over, setOver] = useState<number | null>(null);
  const most = Math.max(1, ...days.flatMap((day) => [day.sent, day.replied]));
  const sent = days.reduce((all, day) => all + day.sent, 0);
  const replied = days.reduce((all, day) => all + day.replied, 0);
  const shown = over === null ? null : days[over];
  return (
    <div className="shadow-card flex flex-col rounded-2xl bg-card p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="text-sm font-semibold">
          {shown ? dayOf(shown.day) : "Last 14 days"}
        </h2>
        <p className="flex gap-4 text-sm text-muted-foreground" role="status">
          <span className="flex items-center gap-1.5">
            <span className={`size-2.5 rounded-sm ${SENT}`} />
            {shown ? shown.sent : sent} sent
          </span>
          <span className="flex items-center gap-1.5">
            <span className={`size-2.5 rounded-sm ${REPLIED}`} />
            {shown ? shown.replied : replied} replied
          </span>
        </p>
      </div>
      {sent || replied ? (
        <>
          <div
            aria-hidden="true"
            className="mt-4 flex h-28 flex-1 items-stretch border-b"
            onMouseLeave={() => setOver(null)}
          >
            {days.map((day, i) => (
              // biome-ignore lint/a11y/noStaticElementInteractions: hover only, and the table below says the same
              <div
                key={day.day}
                onMouseEnter={() => setOver(i)}
                className={`flex flex-1 items-end justify-center gap-0.5 rounded-t-md px-0.5 ${over === i ? "bg-muted" : ""}`}
              >
                {(
                  [
                    [day.sent, SENT],
                    [day.replied, REPLIED],
                  ] as const
                ).map(([count, color]) => (
                  <div
                    key={color}
                    className={`w-full max-w-2.5 rounded-t-[4px] ${color}`}
                    style={{
                      height: count ? `max(4px, ${(100 * count) / most}%)` : 0,
                    }}
                  />
                ))}
              </div>
            ))}
          </div>
          <p
            aria-hidden="true"
            className="mt-1.5 flex justify-between text-xs text-muted-foreground"
          >
            <span>{dayOf(days[0].day)}</span>
            <span>Today</span>
          </p>
          <table className="sr-only">
            <caption>Sent and replied, day by day</caption>
            <thead>
              <tr>
                <th>Day</th>
                <th>Sent</th>
                <th>Replied</th>
              </tr>
            </thead>
            <tbody>
              {days.map((day) => (
                <tr key={day.day}>
                  <td>{dayOf(day.day)}</td>
                  <td>{day.sent}</td>
                  <td>{day.replied}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : (
        <p className="mt-4 text-sm text-muted-foreground">
          Nothing sent yet. Each email you send shows up here.
        </p>
      )}
    </div>
  );
}
