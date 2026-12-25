"use client";

import { Check, Mail, MessagesSquare, SquarePlay } from "lucide-react";
import Link from "next/link";
import type { ComponentType } from "react";

import { XMark } from "@/components/x/XMark";
import type { Plan } from "@/lib/api";
import { MIX, PLAN, VIDEOS_PER_TOPIC } from "@/lib/plan";
import { useGoTo } from "@/lib/query";

const number = (value: number) => value.toLocaleString("en");

const MOST: {
  icon: ComponentType<{ className?: string; "aria-hidden"?: "true" }>;
  kind: keyof typeof PLAN.most;
  what: string;
  how: (most: number) => string;
}[] = [
  {
    icon: Mail,
    kind: "emails",
    what: "work emails of likely buyers",
    how: () => "Accessible to you and your agent",
  },
  {
    icon: SquarePlay,
    kind: "topics",
    what: "YouTube topics searched",
    how: (most) =>
      `Up to ${number(most * VIDEOS_PER_TOPIC)} videos checked for outliers`,
  },
  {
    icon: MessagesSquare,
    kind: "reddit",
    what: "Reddit posts to answer",
    how: () => "Each with a reply written for you",
  },
  {
    icon: XMark,
    kind: "x",
    what: "popular X posts read",
    how: () => "We keep the ones worth a reply",
  },
];

const ALSO = [
  "Send from your own Gmail address",
  "Autopilot sends your emails, spaced over the day",
  "Full addresses, never hidden",
  "Follow the X accounts your buyers read",
];

const day = (date: string) =>
  new Date(date).toLocaleDateString("en", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

export function PlanCard({
  workspaceKey,
  plan,
}: {
  workspaceKey: string;
  plan: Plan;
}) {
  const path = `/workspaces/${workspaceKey}/plan`;
  const buy = useGoTo(`${path}/checkout`);
  const manage = useGoTo(`${path}/manage`);
  // They have a plan, but its last payment failed.
  const stuck = ["on_hold", "past_due", "paused"].includes(plan.status);
  const canManage = plan.available && plan.status !== "";
  const busy = buy.isPending || manage.isPending;
  const { price, credits, most } = PLAN;

  return (
    <>
      <div>
        <h2 className="text-xl font-bold tracking-tight">
          {plan.paid
            ? "You're on the paid plan"
            : "Find new buyers every month"}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {plan.paid && plan.next_billing_at
            ? plan.cancels
              ? `Cancelled. You keep it until ${day(plan.next_billing_at)}.`
              : `Renews on ${day(plan.next_billing_at)}.`
            : plan.paid
              ? `You get ${number(credits)} credits every month.`
              : "The free plan finds some once: 3 emails, 12 videos, 5 Reddit posts and 5 X posts."}
        </p>
      </div>
      {stuck ? (
        <p className="rounded-lg bg-destructive/10 px-3.5 py-2.5 text-sm text-destructive">
          Your last payment didn't go through, so you're on the free plan for
          now. Update your card to get your plan back.
        </p>
      ) : null}
      {plan.available ? null : (
        <p className="text-sm text-muted-foreground">
          The paid plan isn't on sale yet.
        </p>
      )}

      <section
        aria-label="Paid plan"
        className={`shadow-card flex max-w-md flex-col gap-5 rounded-2xl bg-card p-6 ${plan.paid ? "ring-2 ring-primary" : ""}`}
      >
        <p className="text-sm text-muted-foreground">
          <span className="text-3xl font-bold tracking-tight text-foreground">
            ${price}
          </span>{" "}
          a month, plus tax
        </p>
        {plan.paid ? (
          <p className="flex h-10 items-center gap-2 text-sm font-medium text-primary">
            <Check className="size-4" aria-hidden="true" />
            Your plan
          </p>
        ) : stuck || !plan.available ? null : (
          <button
            type="button"
            disabled={busy}
            onClick={() => buy.mutate()}
            className="btn btn-primary h-11! w-full"
          >
            {buy.isPending ? "Opening the payment page" : "Get the paid plan"}
          </button>
        )}
        <div>
          <p className="text-[13px] text-muted-foreground">
            {number(credits)} credits a month, for up to
          </p>
          <ul className="mt-3 flex flex-col gap-3.5">
            {MOST.map(({ icon: Icon, kind, what, how }) => (
              <li key={kind} className="flex gap-3">
                <Icon
                  className="mt-1 size-4 shrink-0 text-primary"
                  aria-hidden="true"
                />
                <div>
                  <p className="text-sm">
                    <span className="text-lg leading-none font-bold tabular-nums">
                      {number(most[kind])}
                    </span>{" "}
                    {what}
                  </p>
                  <p className="text-[13px] text-muted-foreground">
                    {how(most[kind])}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="rounded-2xl bg-primary-soft p-5 text-sm">
        <p className="font-medium">Mix them however you like</p>
        <p className="mt-1">
          One month could be {MIX.emails} emails, {MIX.topics} YouTube topics,{" "}
          {MIX.reddit} Reddit posts and {MIX.x} X posts.
        </p>
      </section>

      <section className="shadow-card rounded-2xl bg-card p-6">
        <h2 className="font-semibold">Also in it</h2>
        <ul className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          {ALSO.map((text) => (
            <li key={text} className="flex gap-2.5">
              <Check
                className="mt-0.5 size-4 shrink-0 text-primary"
                aria-hidden="true"
              />
              {text}
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        {canManage ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => manage.mutate()}
            className={stuck ? "btn btn-primary" : "btn btn-plain"}
          >
            {stuck
              ? "Update your card"
              : plan.paid
                ? "Manage or cancel"
                : "Past invoices"}
          </button>
        ) : null}
        <span className="text-[13px] text-muted-foreground">
          Cancel whenever you like.{" "}
          <Link href="/refunds" className="underline">
            We refund the credits you haven't used
          </Link>
        </span>
      </div>
    </>
  );
}
