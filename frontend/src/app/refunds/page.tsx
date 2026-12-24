import { CalendarClock, CircleCheck, CreditCard } from "lucide-react";
import type { Metadata } from "next";

import { MailLink, PolicyPage } from "@/components/legal/PolicyPage";
import { company } from "@/lib/company";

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
          title: "3 days to ask",
          text: "For a full refund, from your first payment.",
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
          id: "first-payment",
          title: "Your first payment",
          body: (
            <>
              <p>
                If the paid plan isn't for you, ask within 3 days of your first
                payment and we refund all of it. Your account goes back to the
                free plan, and you keep your lists and drafts.
              </p>
            </>
          ),
        },
        {
          id: "renewals",
          title: "After that",
          body: (
            <>
              <p>
                After those 3 days there are no refunds, and none for renewals
                or for moving to a bigger plan.
              </p>
            </>
          ),
        },
        {
          id: "cancelling",
          title: "Cancelling",
          body: (
            <>
              <p>
                You can cancel at any time in Settings, and the plan won't
                renew. You keep it until the end of the time you paid for.
              </p>
            </>
          ),
        },
        {
          id: "mistakes",
          title: "Our mistakes",
          body: (
            <>
              <p>
                If we charged you twice or by mistake, we refund it in full, no
                matter when you tell us.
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
