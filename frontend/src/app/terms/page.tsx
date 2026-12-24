import { PenLine, Scale, Send } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { MailLink, PolicyPage } from "@/components/legal/PolicyPage";
import { company } from "@/lib/company";

export const metadata: Metadata = {
  title: "Terms · whileisleep sales",
  description: "What you agree to when you use whileisleep sales.",
};

/** Not reviewed by a lawyer. What it says must match what the product does. */
export default function TermsPage() {
  const by = company();
  return (
    <PolicyPage
      title="Terms"
      updated="24 December 2026"
      facts={[
        {
          icon: PenLine,
          title: "Your work is yours",
          text: "Your lists and drafts belong to you.",
        },
        {
          icon: Send,
          title: "You are the sender",
          text: "Emails go out in your name, from your mailbox, when you decide.",
        },
        {
          icon: Scale,
          title: "Write to people fairly",
          text: "No spam, no lies, and stop when asked.",
        },
      ]}
      sections={[
        {
          id: "agreeing",
          title: "Agreeing to these terms",
          body: (
            <>
              <p>
                These terms are between you and {by.name}. By creating an
                account you agree to them, for yourself or for the company you
                act for. You must be old enough to make a contract where you
                live.
              </p>
            </>
          ),
        },
        {
          id: "account",
          title: "Your account",
          body: (
            <>
              <p>
                Use your real details, and keep your password to yourself. You
                are responsible for what happens in your account, including what
                the agents you connect do there. If someone else got in, tell us
                at <MailLink email={by.email} />.
              </p>
            </>
          ),
        },
        {
          id: "sending",
          title: "The emails you send",
          body: (
            <>
              <p>
                We help you find people and write to them. Emails go out from
                your own mailbox, either by your hand or, if you connect it,
                through us. Both ways you are the sender by law, and must follow
                the rules where you and the reader live. These differ. In some
                countries you need permission before you write.
              </p>
              <p>
                Nothing goes out through us until you approve it, unless you
                turn on autopilot. Then your agent's emails go out without
                anyone reading them first, and you answer for them as if you had
                sent them yourself. We limit how many go out and when, but can't
                promise that your email provider won't limit or close your
                account.
              </p>
              <p>You agree to:</p>
              <ul>
                <li>
                  write only to people at work, about something relevant to that
                  work
                </li>
                <li>
                  say who you are, with a real postal address where that is
                  required
                </li>
                <li>say nothing false</li>
                <li>
                  stop when someone asks, and add them to your do-not-contact
                  list
                </li>
              </ul>
            </>
          ),
        },
        {
          id: "found-people",
          title: "People we find for you",
          body: (
            <>
              <p>
                Some people and work addresses come from Icypeas. Its rules
                protect them, so for these people you also agree to:
              </p>
              <ul>
                <li>
                  use their details only for business, and only about their role
                  at work
                </li>
                <li>
                  say in your first email or message who you are and that you
                  found their work details through Icypeas, and give them a
                  free, simple way to object. We add these lines for you, so
                  leave them in
                </li>
                <li>stop at once when someone objects</li>
                <li>
                  delete a person's details within 30 days when we tell you they
                  opted out, also where you copied them
                </li>
                <li>
                  follow data protection law, and not pass the details on to
                  anyone who hasn't agreed to the same in writing
                </li>
              </ul>
              <p>
                We keep a record of who received which details, and show it to
                Icypeas if it asks.
              </p>
            </>
          ),
        },
        {
          id: "not-allowed",
          title: "What isn't allowed",
          body: (
            <>
              <p>
                Don't send bulk email from our lists, sell or share the people
                in them, harass or deceive anyone, write to people who told you
                to stop, get into data that isn't yours, or get around our
                limits. We may suspend an account that does.
              </p>
            </>
          ),
        },
        {
          id: "accuracy",
          title: "Check before you send",
          body: (
            <>
              <p>
                Names, addresses, reasons and drafts come from public pages,
                from AI and from your agent. They can be wrong or out of date.
                Read each one before you use it.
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
                You connect your own agent. Your agreement with the company
                behind it covers it, including what they charge you and what
                they do with your data.
              </p>
              <p>
                The YouTube page uses YouTube API Services. By using it you
                agree to the{" "}
                <a href="https://www.youtube.com/t/terms">
                  YouTube Terms of Service
                </a>
                .
              </p>
              <p>
                You post Reddit replies and posts on X yourself, from your own
                account. Follow Reddit's and X's rules and those of each
                subreddit, and say so when the product you mention is yours.
              </p>
            </>
          ),
        },
        {
          id: "paying",
          title: "Paying",
          body: (
            <>
              <p>
                The free plan costs nothing. The paid plans renew every month
                until you cancel, and you see the price before you pay. If you
                move to a bigger plan, you pay for a new month at once, less
                what is left of the old one. Moving to a smaller plan starts
                with your next payment. Dodo Payments sells it for us: they take
                the payment, add the tax that applies and send the invoice. You
                can cancel under Settings. The{" "}
                <Link href="/refunds">refund policy</Link> says when you get
                your money back.
              </p>
              <p>
                Pro includes one short 3D video for every day of your
                subscription. We agree on the topics and the calendar with you
                first, and then our team makes them.
              </p>
            </>
          ),
        },
        {
          id: "content",
          title: "What belongs to whom",
          body: (
            <>
              <p>
                What you add stays yours. You let us store and process it to run
                the product for you. The{" "}
                <Link href="/privacy">privacy policy</Link> says what happens to
                it. The software and the brand are ours.
              </p>
            </>
          ),
        },
        {
          id: "no-guarantee",
          title: "No guarantee",
          body: (
            <>
              <p>
                We provide the product as it is. We work to keep it running, but
                can't promise that it never stops, that an address works or that
                anyone answers.
              </p>
            </>
          ),
        },
        {
          id: "liability",
          title: "Limit of liability",
          body: (
            <>
              <p>
                As far as the law allows, we aren't liable for indirect losses
                such as lost profit or data, and our total liability is limited
                to what you paid us in the 12 months before the claim. Nothing
                here limits rights the law says can't be limited.
              </p>
            </>
          ),
        },
        {
          id: "leaving",
          title: "Leaving",
          body: (
            <>
              <p>
                You can leave at any time. Write to us and we delete your
                account. We may close an account that breaks these terms, or end
                the product with reasonable notice.
              </p>
            </>
          ),
        },
        {
          id: "changes",
          title: "Changes and law",
          body: (
            <>
              <p>
                If a change to these terms matters to you, we tell you by email
                or in the app before it takes effect.
                {by.law
                  ? ` These terms follow the law of ${by.law}, along with any consumer rights you have where you live.`
                  : ""}
              </p>
            </>
          ),
        },
      ]}
    />
  );
}
