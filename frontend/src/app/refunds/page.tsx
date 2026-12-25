import { CalendarClock, CircleCheck, CreditCard } from "lucide-react";
import type { Metadata } from "next";

import { MailLink, PolicyPage } from "@/components/legal/PolicyPage";
import { company } from "@/lib/company";
import { CREDITS } from "@/lib/plan";

const number = (n: number) => n.toLocaleString("en");

export const metadata: Metadata = {
  title: "Refund policy · whileisleep sales",
  description: "How to cancel the paid plan, and when you get your money back.",
};

/** Not reviewed by a lawyer. What it says must match what the product does. */
export default function RefundsPage() {
  const by = company();
  return (
    <PolicyPage
      title="Refund policy"
      updated="24 December 2026"
      facts={[
        {
          icon: CalendarClock,
          title: "Ask at any time",
          text: "While your plan is active, for the credits you haven't used.",
        },
        {
          icon: CircleCheck,
          title: "Cancel whenever you like",
          text: "You keep the plan until the time you paid for ends.",
        },
        {
          icon: CreditCard,
          title: "Our mistakes, in full",
          text: "Whenever you tell us.",
        },
      ]}
      sections={[
        {
          id: "unused-credits",
          title: "Credits you haven't used",
          body: (
            <>
              <p>
                If the paid plan isn't for you, ask at any time while it is
                active.{" "}
                <strong>
                  We refund the share of your last payment that matches the
                  credits you haven't used this month.
                </strong>{" "}
                With all {number(CREDITS)} credits left that is everything you
                paid. With half of them left it is half.
              </p>
              <p>
                Your plan ends when we refund it. Your account goes back to the
                free plan, and you keep your lists and drafts.
              </p>
            </>
          ),
        },
        {
          id: "earlier-months",
          title: "Earlier months",
          body: (
            <>
              <p>
                Credits don't carry over to the next month, so there is no
                refund for months that have ended, or for a plan that is no
                longer active.
              </p>
            </>
          ),
        },
        {
          id: "others",
          title: "Other services",
          body: (
            <>
              <p>
                What you pay for your agent is between you and the company
                behind it. We can't refund it.
              </p>
            </>
          ),
        },
        {
          id: "how",
          title: "How to ask",
          body: (
            <>
              <p>
                Write to <MailLink email={by.email} /> from the address you log
                in with, and tell us which payment it is about. The money goes
                back to the way you paid, usually within 5 to 10 business days
                after we approve it.
              </p>
            </>
          ),
        },
      ]}
    />
  );
}
