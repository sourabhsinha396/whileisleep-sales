import type { Item, SkipReason } from "@/lib/api";

/** Why someone is skipped: what is wrong first, then what about it. */
export const REASONS: [string, [SkipReason, string][]][] = [
  [
    "Not a good lead",
    [
      ["wrong_company", "Wrong company"],
      ["wrong_person", "Wrong person"],
      ["not_a_fit", "Something else"],
    ],
  ],
  [
    "Bad draft",
    [
      ["wrong_facts", "Facts are wrong"],
      ["wrong_tone", "Doesn't sound like me"],
      ["bad_draft", "Something else"],
    ],
  ],
];

export const withFooter = (body: string, footer: string) =>
  [body.trim(), footer].filter(Boolean).join("\n\n");

/** Opens the person's own mail app with everything filled in. */
export function mailto(
  item: Pick<Item, "email">,
  subject: string,
  body: string,
) {
  const query = `subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(
    body.replaceAll("\n", "\r\n"),
  )}`;
  return `mailto:${encodeURIComponent(item.email).replaceAll("%40", "@")}?${query}`;
}

/** Opens a filled-in Gmail tab, in the account with this address if they're signed in to it. */
export function gmailLink(
  item: Pick<Item, "email">,
  subject: string,
  body: string,
  from: string,
) {
  const fields = Object.entries({
    authuser: from,
    view: "cm",
    fs: "1",
    to: item.email,
    su: subject,
    body,
  });
  return `https://mail.google.com/mail/?${fields
    .filter(([, value]) => value)
    .map(([name, value]) => `${name}=${encodeURIComponent(value)}`)
    .join("&")}`;
}

/** A day, such as 4 Jan. */
export const dayOf = (at: string) =>
  new Date(at).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });

export const titleOf = (item: Pick<Item, "name" | "company" | "domain">) =>
  item.name || item.company || item.domain;

export const EMAIL_NOTE: Record<Item["email_status"], string> = {
  "": "",
  published: "Published on their site",
  checked: "Checked",
  guess: "Not checked",
  given: "Added by you",
};
