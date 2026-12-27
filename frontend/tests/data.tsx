import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";

import { Toaster } from "@/components/ui/sonner";
import type { Item, Workspace } from "@/lib/api";
import { QueryProvider } from "@/lib/query";

export const item = (changes: Partial<Item> = {}): Item => ({
  id: 1,
  status: "waiting",
  note: "",
  reason: "They hire engineers.",
  is_sample: true,
  is_first: false,
  can_postpone: true,
  audience: "Engineering managers",
  name: "Anna Ek",
  role: "Founder",
  company: "Hirely",
  domain: "hirely.com",
  about: "Hiring platform",
  country: "",
  linkedin: "",
  headline: "",
  bio: "",
  company_size: null,
  source_url: "https://hirely.com/about",
  email: "anna@hirely.com",
  email_hidden: false,
  source_note: "",
  email_status: "published",
  subject: "Your tests",
  body: "Hi Anna",
  follow_up: "",
  sent_at: null,
  follow_up_due: false,
  follow_up_on: null,
  followed_up: [],
  linkedin_note: "",
  linkedin_message: "",
  linkedin_at: null,
  linkedin_messaged_at: null,
  reply_kind: "",
  reply_said: "",
  answer: "",
  meeting_at: null,
  problems: [],
  ...changes,
});

export const workspace = (changes: Partial<Workspace> = {}): Workspace => ({
  key: "k1",
  name: "Tests4Hire",
  website: "tests4hire.com",
  reading: "done",
  about: "Hiring tests",
  where: "",
  competitors: "",
  audiences_confirmed: false,
  sender_name: "",
  sender_email: "",
  mail_app: "device",
  postal_address: "",
  tone: "",
  never_say: "",
  reply_length: "short",
  reply_instructions: "",
  agent_instructions: "",
  hidden_pages: [],
  audiences: [],
  facts: [],
  ...changes,
});

/** Answers "METHOD /path" with a value, or with what a function makes of the body. Returns the calls. */
export function fakeApi(routes: Record<string, unknown>) {
  const calls: { route: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      const route = `${init.method} ${url.replace("/api", "").split("?")[0]}`;
      const body = init.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ route, body });
      const answer = routes[route];
      if (answer instanceof Error)
        return Response.json({ detail: answer.message }, { status: 400 });
      const value = typeof answer === "function" ? answer(body) : answer;
      return Response.json(value ?? {});
    }),
  );
  return calls;
}

export const show = (ui: ReactNode) =>
  render(
    <QueryProvider>
      {ui}
      <Toaster />
    </QueryProvider>,
  );
