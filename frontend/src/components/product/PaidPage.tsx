"use client";

import { CircleCheck, Clock, Loader2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import type { PlanName } from "@/lib/api";
import { PLANS } from "@/lib/plan";
import { usePlan } from "@/lib/query";

const ASK_EVERY = 3_000;
// Dodo took 49 seconds to charge a saved card.
const GIVE_UP_AFTER = 120_000;

/** Where people land after paying. We ask Dodo about their payment, whatever the address says. */
export function PaidPage({
  workspaceKey,
  wanted,
}: {
  workspaceKey: string;
  wanted: PlanName;
}) {
  const [waiting, setWaiting] = useState(true);
  const plan = usePlan(waiting ? ASK_EVERY : false);
  // Someone moving up to Pro already pays for Starter.
  const paid = Boolean(plan.data?.paid && plan.data.plan === wanted);
  useEffect(() => {
    const timer = setTimeout(() => setWaiting(false), paid ? 0 : GIVE_UP_AFTER);
    return () => clearTimeout(timer);
  }, [paid]);
  const [Icon, title, text] = paid
    ? [
        CircleCheck,
        `You're on ${PLANS[wanted].name}`,
        "Thank you. Dodo Payments, who handled the payment, emails you the invoice.",
      ]
    : waiting
      ? [Loader2, "Checking your payment", "This can take a minute."]
      : [
          Clock,
          "We don't see your payment yet",
          "Some banks take a while, in India up to two days. You don't have to stay here: the plan starts by itself once the payment is through. If it doesn't go through, you keep the plan you had.",
        ];
  return (
    <>
      <PageHeader title="Your plan" />
      <div className="w-full max-w-xl p-4 md:p-6">
        <section
          aria-live="polite"
          className="shadow-card flex flex-col items-start gap-4 rounded-2xl bg-card p-6"
        >
          <Icon
            className={`size-8 ${paid ? "text-primary" : "text-muted-foreground"} ${Icon === Loader2 ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          <div>
            <h2 className="text-lg font-semibold">{title}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{text}</p>
          </div>
          {paid ? (
            <Link
              href={`/w/${workspaceKey}/outreach`}
              className="btn btn-primary"
            >
              Find people
            </Link>
          ) : waiting ? null : (
            <Link
              href={`/w/${workspaceKey}/settings`}
              className="btn btn-plain"
            >
              Back to your plan
            </Link>
          )}
        </section>
      </div>
    </>
  );
}
