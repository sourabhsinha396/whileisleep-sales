import { EyeOff, MailX, Trash2 } from "lucide-react";
import type { Metadata } from "next";

import { MailLink, PolicyPage } from "@/components/legal/PolicyPage";
import { company } from "@/lib/company";

export const metadata: Metadata = {
  title: "Privacy policy · whileisleep sales",
  description:
    "What we keep about you and the people you write to, who else sees it, and how to have it deleted.",
};

/** Every service here is one the code calls. A new one is added here too. */
const SERVICES = [
  ["Brevo", "sends our emails about your account."],
  [
    "Dodo Payments",
    "takes your payment if you buy the paid plan. They get your name, email address and card details. We never see your card.",
  ],
  [
    "OpenRouter",
    "passes text from your website, and public posts from Reddit and X, to an AI model, to write your product page and drafts.",
  ],
  [
    "Icypeas",
    "finds people at companies that may need a customer's product, and their work email address.",
  ],
  ["Reoon", "checks whether a work email address exists."],
  ["YouTube API Services", "finds the videos and channels we show you."],
  ["X", "finds the posts we show you."],
  [
    "Google",
    "tells us whether a company's domain can receive email, and sends your emails if you connect your account.",
  ],
];

/** Not reviewed by a lawyer. What it says must match what the product does. */
export default function PrivacyPage() {
  const by = company();
  return (
    <PolicyPage
      title="Privacy policy"
      updated="24 December 2026"
      facts={[
        {
          icon: EyeOff,
          title: "We don't sell data",
          text: "Not yours, and not that of the people you write to.",
        },
        {
          icon: MailX,
          title: "Your mailbox is yours",
          text: "If you connect it, we can send from it. We can't read it.",
        },
        {
          icon: Trash2,
          title: "Ask us to delete it",
          text: "One email is enough, with or without an account.",
        },
      ]}
      sections={[
        {
          id: "who-we-are",
          title: "Who we are",
          body: (
            <>
              <p>
                {by.name} runs whileisleep sales.
                {by.address ? ` Our address is ${by.address}.` : ""} For
                anything here, write to <MailLink email={by.email} />.
              </p>
            </>
          ),
        },
        {
          id: "account",
          title: "If you have an account",
          body: (
            <>
              <p>We keep:</p>
              <ul>
                <li>your email address, and your password only as a hash</li>
                <li>
                  what you or your agent tell us about your products, and what
                  we read on your website
                </li>
                <li>
                  the people you write to, your drafts, and what happened to
                  them
                </li>
                <li>which agents you connected, and when they last used it</li>
                <li>
                  keys you add for other services, encrypted. We use them only
                  for what you do here, and never show them again
                </li>
              </ul>
              <p>
                We use this to run the product, to help you and to stop abuse.
                Your lists and drafts are only shown to you and the agents you
                connect.
              </p>
            </>
          ),
        },
        {
          id: "listed",
          title: "If someone wrote to you, or might",
          body: (
            <>
              <p>
                We may keep your name, your role, your company, its website and
                size, your work email address, with where we found it, and your
                LinkedIn page with the headline and bio on it. This comes from
                your company's public website, from public launch announcements,
                from Icypeas, a directory of people at companies, or from a
                customer or their agent. Sometimes we work out a likely address
                from a founder's name and the company's domain.
              </p>
              <p>
                We keep it because businesses have a legitimate interest in
                contacting other businesses about something relevant. You can
                object at any time. Write to <MailLink email={by.email} /> and
                we delete your details and block your address for all our
                customers. To make the block work, we keep the address itself on
                that list, and use it for nothing else.
              </p>
              <p>
                The company that wrote to you decides what to send and why, so
                you can also ask them.
              </p>
            </>
          ),
        },
        {
          id: "agents",
          title: "Agents you connect",
          body: (
            <>
              <p>
                When you connect Claude, ChatGPT or another agent, it can read
                and add to the products you allow. What it reads goes to the
                company that runs it, under your agreement with them. You can
                disconnect an agent at any time on the Agent page.
              </p>
            </>
          ),
        },
        {
          id: "services",
          title: "Services we use",
          body: (
            <>
              <p>
                We share data only with what we need to run the product, besides
                the servers it runs on:
              </p>
              <ul>
                {SERVICES.map(([name, does]) => (
                  <li key={name}>
                    <strong>{name}</strong> {does}
                  </li>
                ))}
              </ul>
            </>
          ),
        },
        {
          id: "google-account",
          title: "Your Google account, if you connect it",
          body: (
            <>
              <p>
                You can let us send emails from your Gmail or Google Workspace
                account. We ask Google for your address and for permission to
                send, and nothing else. We can't read, change or delete your
                mail.
              </p>
              <p>
                We only use this to send the emails you approve or, if you turn
                on autopilot, the ones your agent schedules. We keep the
                permission encrypted, with a copy of each email we sent for you
                and when. We don't share it, use it for advertising or use it to
                train AI. It ends when you press Disconnect, or remove us in
                your Google account.
              </p>
              <p>
                Our use of information received from Google APIs follows the{" "}
                <a href="https://developers.google.com/terms/api-services-user-data-policy">
                  Google API Services User Data Policy
                </a>
                , including the Limited Use requirements.
              </p>
            </>
          ),
        },
        {
          id: "youtube",
          title: "YouTube",
          body: (
            <>
              <p>
                Our YouTube page uses YouTube API Services, so{" "}
                <a href="http://www.google.com/policies/privacy">
                  Google's privacy policy
                </a>{" "}
                applies too. We send YouTube the topics and channels you look
                up. We never ask for access to your YouTube account. What
                YouTube tells us about videos is read again or deleted within 30
                days. The examples on the 3D Shorts page are played by YouTube
                and Instagram, which see your IP address when you open that
                page.
              </p>
            </>
          ),
        },
        {
          id: "x",
          title: "X",
          body: (
            <p>
              When you look for posts on X, we send X the topics and accounts to
              look for. We never ask for access to your X account and can't post
              there. What X tells us about posts is deleted within 30 days of
              the last look.
            </p>
          ),
        },
        {
          id: "reddit",
          title: "Reddit",
          body: (
            <>
              <p>
                When you look for Reddit posts, a data service we use reads
                public posts in your subreddits, and an AI model picks the ones
                that fit and drafts replies. The data service only gets the
                names of the subreddits. We don't keep who wrote a post, and we
                delete posts you didn't answer within 30 days. We never ask for
                access to your Reddit account.
              </p>
            </>
          ),
        },
        {
          id: "cookies",
          title: "Cookies",
          body: (
            <>
              <p>
                We set one cookie, which keeps you logged in, and your browser
                remembers whether you picked light or dark. We use no tracking
                or advertising cookies.
              </p>
            </>
          ),
        },
        {
          id: "how-long",
          title: "How long we keep it",
          body: (
            <>
              <p>
                We keep your data while your account is open. When you ask us to
                delete it, we do so within 30 days, except records the law makes
                us keep.
              </p>
            </>
          ),
        },
        {
          id: "rights",
          title: "Your rights",
          body: (
            <>
              <p>
                You can ask to see, correct, export or delete your data, or
                object to how we use it. Write to <MailLink email={by.email} />.
                You can also complain to your data protection authority.
              </p>
            </>
          ),
        },
        {
          id: "changes",
          title: "Changes",
          body: (
            <>
              <p>
                We change this page and its date when something changes. If it
                matters to you, we tell you by email or in the app first.
              </p>
            </>
          ),
        },
      ]}
    />
  );
}
