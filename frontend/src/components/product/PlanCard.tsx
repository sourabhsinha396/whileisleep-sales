"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Clapperboard,
  Mail,
  MessagesSquare,
  SquarePlay,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ComponentType } from "react";
import { toast } from "sonner";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { XMark } from "@/components/x/XMark";
import { call, type Plan, type PlanName } from "@/lib/api";
import { MIX, PLANS, VIDEOS_PER_TOPIC } from "@/lib/plan";
import { useGoTo } from "@/lib/query";

const number = (value: number) => value.toLocaleString("en");

const MOST: {
  icon: ComponentType<{ className?: string; "aria-hidden"?: "true" }>;
  kind: keyof (typeof PLANS)["starter"]["most"];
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
  const router = useRouter();
  const client = useQueryClient();
  const buy = useGoTo(`${path}/checkout`);
  const manage = useGoTo(`${path}/manage`);
  const cost = useMutation({
    mutationFn: () =>
      call<{ cents: number; currency: string }>("POST", "/plan/cost", {
        plan: "pro",
      }),
  });
  const change = useMutation({
    mutationFn: (name: PlanName) =>
      call<Plan>("POST", "/plan/change", { plan: name }),
    onSuccess: (now, name) => {
      client.setQueryData(["plan"], now);
      // Their card is charged a moment later, so that page waits for it.
      if (now.plan !== name && !now.next_plan)
        router.push(`/w/${workspaceKey}/paid?plan=${name}`);
      else if (now.next_plan)
        toast.success(`You move to ${PLANS[now.next_plan].name} later`);
      else toast.success(`You stay on ${PLANS[now.plan].name}`);
    },
  });
  // They have a plan, but its last payment failed.
  const stuck = ["on_hold", "past_due", "paused"].includes(plan.status);
  const canManage = plan.available && plan.status !== "";
  // Not for accounts that we set to paid by hand.
  const canChange = plan.paid && plan.status === "active" && !plan.cancels;
  const busy =
    buy.isPending || manage.isPending || cost.isPending || change.isPending;

  const button = (name: PlanName) => {
    if (plan.paid && plan.plan === name && !plan.next_plan)
      return (
        <p className="flex h-10 items-center gap-2 text-sm font-medium text-primary">
          <Check className="size-4" aria-hidden="true" />
          Your plan
        </p>
      );
    if (plan.next_plan === name && plan.next_billing_at)
      return (
        <p className="flex h-10 items-center text-sm text-muted-foreground">
          Starts on {day(plan.next_billing_at)}
        </p>
      );
    if (plan.moving_up)
      return (
        <p className="text-sm text-muted-foreground">
          Your payment is on its way. Pro starts by itself once it's through. In
          India that can take two days.
        </p>
      );
    if (stuck || !plan.on_sale.includes(name) || (plan.paid && !canChange))
      return null;
    const [label, press] = !plan.paid
      ? [
          buy.isPending && buy.variables?.plan === name
            ? "Opening the payment page"
            : `Get ${PLANS[name].name}`,
          () => buy.mutate({ plan: name }),
        ]
      : plan.plan === name
        ? [`Stay on ${PLANS[name].name}`, () => change.mutate(name)]
        : name === "pro"
          ? ["Move up to Pro", () => cost.mutate()]
          : ["Move to Starter", () => change.mutate(name)];
    return (
      <button
        type="button"
        disabled={busy}
        onClick={press}
        className={`btn h-11! w-full ${(plan.paid ? "pro" : "starter") === name ? "btn-primary" : "btn-plain"}`}
      >
        {label}
      </button>
    );
  };

  return (
    <>
      <div>
        <h2 className="text-xl font-bold tracking-tight">
          {plan.paid
            ? `You're on ${PLANS[plan.plan].name}`
            : "Find new buyers every month"}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {plan.paid && plan.next_billing_at
            ? plan.cancels
              ? `Cancelled. You keep it until ${day(plan.next_billing_at)}.`
              : `Renews on ${day(plan.next_billing_at)}.`
            : plan.paid
              ? `You get ${number(PLANS[plan.plan].credits)} credits every month.`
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
          The paid plans aren't on sale yet.
        </p>
      )}

      <div className="grid gap-4 @2xl:grid-cols-2">
        {(["starter", "pro"] as const).map((name) => {
          const { price, credits, who, most } = PLANS[name];
          return (
            <section
              key={name}
              aria-label={PLANS[name].name}
              className={`shadow-card flex flex-col gap-5 rounded-2xl bg-card p-6 ${plan.paid && plan.plan === name ? "ring-2 ring-primary" : ""}`}
            >
              <div>
                <h3 className="font-semibold">{PLANS[name].name}</h3>
                <p className="text-[13px] text-muted-foreground">{who}</p>
                <p className="mt-3 text-sm text-muted-foreground">
                  <span className="text-3xl font-bold tracking-tight text-foreground">
                    ${price}
                  </span>{" "}
                  a month, plus tax
                </p>
              </div>
              {button(name)}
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
                  {name === "pro" ? (
                    <li className="flex gap-3">
                      <Clapperboard
                        className="mt-1 size-4 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <div>
                        <p className="text-sm">
                          <span className="text-lg leading-none font-bold">
                            1
                          </span>{" "}
                          3D video for every day, made by our team
                        </p>
                        <p className="text-[13px] text-muted-foreground">
                          We plan the topics with you, and it takes no credits.{" "}
                          <Link
                            href={`/w/${workspaceKey}/shorts`}
                            className="underline"
                          >
                            See examples
                          </Link>
                        </p>
                      </div>
                    </li>
                  ) : null}
                </ul>
              </div>
            </section>
          );
        })}
      </div>

      <section className="rounded-2xl bg-primary-soft p-5 text-sm">
        <p className="font-medium">Mix them however you like</p>
        <p className="mt-1">
          On Starter, one month could be {MIX.emails} emails, {MIX.topics}{" "}
          YouTube topics, {MIX.reddit} Reddit posts and {MIX.x} X posts.
        </p>
        {/* <p className="mt-1.5 text-[13px] text-muted-foreground">
          Each number above is for spending all {number(CREDITS)} or{" "}
          {number(PLANS.pro.credits)} credits on that alone. Pro's Reddit and X
          numbers take five products, with Starter's in each. An email we don't
          find takes no credits.
        </p> */}
      </section>

      <section className="shadow-card rounded-2xl bg-card p-6">
        <h2 className="font-semibold">In both plans</h2>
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
            onClick={() => manage.mutate(undefined)}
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
            Full refund within 3 days of your first payment
          </Link>
        </span>
      </div>

      <Dialog open={Boolean(cost.data)} onOpenChange={() => cost.reset()}>
        <DialogContent>
          <DialogTitle>Move up to Pro?</DialogTitle>
          <DialogDescription>
            {cost.data
              ? `We charge ${new Intl.NumberFormat("en", { style: "currency", currency: cost.data.currency }).format(cost.data.cents / 100)} to your card today, tax included. That's a new month of Pro, less what is left of Starter. From then on it's $${PLANS.pro.price} a month, plus tax.`
              : null}
          </DialogDescription>
          <button
            type="button"
            disabled={change.isPending}
            onClick={() =>
              change.mutate("pro", { onSettled: () => cost.reset() })
            }
            className="btn btn-primary"
          >
            {change.isPending ? "One moment" : "Pay and move up"}
          </button>
        </DialogContent>
      </Dialog>
    </>
  );
}
