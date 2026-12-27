export type Reading = "reading" | "done" | "ask";
export type Status =
  | "lead"
  | "finding"
  | "no_email"
  | "waiting"
  | "sent"
  | "replied"
  | "not_interested"
  | "skipped";
export type View = "waiting" | "follow_up" | "sent" | "discarded";
export type Action =
  | "sent"
  | "followed_up"
  | "stop"
  | "connected"
  | "messaged"
  | "replied"
  | "meeting"
  | "not_interested"
  | "skip"
  | "later"
  | "undo";
export type SkipReason =
  | "not_a_fit"
  | "wrong_company"
  | "wrong_person"
  | "bad_draft"
  | "wrong_facts"
  | "wrong_tone"
  | "off_topic";
export type FactKind = "pricing" | "capability" | "proof" | "process";

export interface Me {
  email: string;
  name: string;
  paid: boolean;
  /** We asked them to confirm their address, and they haven't yet. */
  confirm_email: boolean;
  workspaces: { key: string; name: string; website: string }[];
}
/** Where the account stands with paying. */
export interface Plan {
  paid: boolean;
  /** Whether it can be bought here. */
  available: boolean;
  /** Empty for someone who never paid. */
  status: string;
  next_billing_at: string | null;
  cancels: boolean;
}
export type UsageKind = "emails" | "reddit" | "x" | "youtube";
/** What an account's credits went on. */
export interface Report extends MonthUse {
  paid: boolean;
  /** Null on the free plan, whose credits come once. */
  resets_on: string | null;
  kinds: { kind: UsageKind; used: number }[];
  earlier: { month: string; used: number }[];
  /** What each thing takes. */
  prices: Record<string, number>;
}
export interface AudienceFields {
  name: string;
  problem: string;
  offer: string;
  role: string;
  not_fit: string;
  /** Two-letter codes. Empty: anywhere. */
  countries: string[];
  size_min: number | null;
  size_max: number | null;
  /** They buy it for their company or own business. */
  for_work: boolean;
}
export type Audience = AudienceFields & { id: number };
export interface Fact {
  id: number;
  kind: FactKind;
  text: string;
  origin: "website" | "agent" | "person";
}
export type ReplyLength = "short" | "medium" | "detailed";
export type Service =
  "icypeas" | "reoon" | "youtube" | "apify" | "x" | "openrouter";
/** `ending` is the key's last 4 characters, and "" when they have none. */
export interface ApiKey {
  service: Service;
  ending: string;
  /** The most requests we make with it in a day, and how many it made today. */
  daily_limit: number;
  used_today: number;
}
/** What "Open in email" opens: the mail app on their device, or Gmail in a new tab. */
export type MailApp = "device" | "gmail";
export type HiddenPage = "youtube" | "reddit" | "x";
export interface WorkspaceFields {
  name: string;
  about: string;
  where: string;
  competitors: string;
  audiences_confirmed: boolean;
  sender_name: string;
  /** The address they write from by hand. */
  sender_email: string;
  mail_app: MailApp;
  postal_address: string;
  tone: string;
  never_say: string;
  /** How their Reddit replies are written, by us and by their agent. */
  reply_length: ReplyLength;
  reply_instructions: string;
  /** What they want their own agent to do. */
  agent_instructions: string;
  /** Pages they took out of the menu. */
  hidden_pages: HiddenPage[];
}
export interface Workspace extends WorkspaceFields {
  key: string;
  website: string;
  reading: Reading;
  audiences: Audience[];
  facts: Fact[];
}
export interface Step {
  key: string;
  /** Folded away, and left out of the count. */
  optional: boolean;
  /** We saw it ourselves, so it can't be unticked. */
  seen: boolean;
  done: boolean;
}
export interface Draft {
  subject: string;
  body: string;
  follow_up: string;
}
/** Sent by hand: with the request to connect, and once they accept. */
export interface LinkedInDraft {
  note: string;
  message: string;
}
export interface Item extends Draft {
  id: number;
  status: Status;
  note: string;
  reason: string;
  is_sample: boolean;
  is_first: boolean;
  can_postpone: boolean;
  audience: string;
  name: string;
  role: string;
  company: string;
  domain: string;
  about: string;
  country: string;
  linkedin: string;
  /** What they say about themselves on LinkedIn. */
  headline: string;
  bio: string;
  /** How many people work there. */
  company_size: number | null;
  source_url: string;
  email: string;
  email_hidden: boolean;
  /** Goes above the footer of the first email. */
  source_note: string;
  email_status: "" | "published" | "checked" | "guess" | "given";
  sent_at: string | null;
  follow_up_due: boolean;
  /** The day it comes back, if they don't answer. */
  follow_up_on: string | null;
  followed_up: string[];
  linkedin_note: string;
  linkedin_message: string;
  /** When they were asked to connect, and when the message went out. */
  linkedin_at: string | null;
  linkedin_messaged_at: string | null;
  /** What they answered, in their agent's words, and the answer drafted for it. */
  reply_kind: "" | "interested" | "question" | "objection" | "wrong_person";
  reply_said: string;
  answer: string;
  meeting_at: string | null;
  /** Why the draft can't go out as it is. */
  problems: string[];
}
export interface Today {
  /** Everyone so far. */
  funnel: {
    found: number;
    emails: number;
    sent: number;
    replied: number;
    meetings: number;
  };
  /** The last two weeks, oldest first. */
  days: { day: string; sent: number; replied: number }[];
  items: Item[];
  follow_ups: number;
  /** Video ideas waiting on the YouTube page. */
  ideas: number;
  /** Outlier videos. */
  videos: number;
  /** Whether we're still finding a new account's videos and posts. */
  finding: boolean;
  /** Posts waiting on the Reddit page. */
  reddit_posts: number;
  x_posts: number;
  /** Emails their agent wants to send. */
  to_approve: number;
  waiting: number;
  /** People we found, without their address yet. */
  leads: number;
  sent_this_week: number;
  replied_this_week: number;
  footer: string;
}
/** The credits a paid account has used this month, over all its products. */
export interface MonthUse {
  used: number;
  limit: number;
}
export interface Outreach {
  /** Null on the free plan. */
  month: MonthUse | null;
  /** What finding one email takes. */
  email_credits: number;
  /** How many more emails they can find. */
  emails_left: number;
  /** Finding emails runs on their own key. */
  own_key?: boolean;
  finding_people: boolean;
  /** What the last search for people came to. */
  people_note: string;
  /** Why they can't look for more people now. */
  people_blocked: string;
  items: Item[];
  counts: Record<View, number>;
}
export type IdeaStatus = "waiting" | "making" | "made" | "skipped";
export interface Topic {
  id: number;
  text: string;
  problem: string;
  outliers: number;
}
export interface Channel {
  id: number;
  title: string;
  handle: string;
  url: string;
  avatar_url: string;
  subscribers: number | null;
  problem: string;
  outliers: number;
}
export interface Video {
  id: number;
  title: string;
  url: string;
  thumbnail_url: string;
  channel: string;
  channel_id: number;
  /** The topic that found it. Null when it comes from a watched channel. */
  topic_id: number | null;
  is_short: boolean;
  published_at: string;
  views: number;
  usual_views: number;
  times_usual: number;
  /** On the ones picked for a new account: why. */
  why: string;
}
export interface Idea {
  id: number;
  title: string;
  hook: string;
  outline: string;
  why: string;
  status: IdeaStatus;
  link: string;
  videos: Video[];
}
export interface YouTube {
  /** Only the paid plan finds more. */
  paid: boolean;
  month: MonthUse | null;
  /** Whether we're still finding a new account's first videos. */
  finding: boolean;
  /** Whether we're looking for more, and why the last look didn't work. */
  refreshing: boolean;
  note: string;
  suggested_topics: string[];
  topics: Topic[];
  channels: Channel[];
  videos: Video[];
  ideas: Idea[];
}
export interface XSearch {
  id: number;
  kind: "topic" | "account";
  /** The words, or the account's name without the @. */
  text: string;
  author: string;
  problem: string;
  found: number;
}
export interface XPost {
  id: number;
  url: string;
  text: string;
  handle: string;
  author: string;
  avatar_url: string;
  followers: number | null;
  published_at: string;
  views: number;
  likes: number;
  replies: number;
  /** Null when a topic found it. */
  usual_views: number | null;
  times_usual: number | null;
}
export type XDraftStatus = "waiting" | "removed";
export interface XDraft {
  id: number;
  is_reply: boolean;
  text: string;
  status: XDraftStatus;
  source_id: string;
  source_handle: string;
  /** The post it comes from. Null once that's gone from our side, after a month. */
  post: XPost | null;
}
export interface XPage {
  looking: boolean;
  /** Why the last look didn't work. */
  note: string;
  /** Why they can't look again now. Empty when they can. */
  blocked: string;
  /** Null on the free plan. An account takes 2. */
  month: MonthUse | null;
  searches: XSearch[];
  posts: XPost[];
  drafts: XDraft[];
}
export type PostStatus = "waiting" | "replied" | "skipped";
export interface RedditPost {
  id: number;
  subreddit: string;
  title: string;
  body: string;
  url: string;
  score: number;
  comments: number;
  posted_at: string;
  why: string;
  /** Whether the product is an honest answer here. */
  mention: boolean;
  reply: string;
  status: PostStatus;
}
export interface Subreddit {
  id: number;
  name: string;
  rules: string;
  problem: string;
}
export interface Reddit {
  looking: boolean;
  /** What the last search has to say, when it found nothing. */
  note: string;
  /** Why they can't look now. */
  blocked: string;
  /** Null on the free plan. */
  month: MonthUse | null;
  most_subreddits: number;
  subreddits: Subreddit[];
  posts: RedditPost[];
}
export interface Connection {
  id: number;
  name: string;
  workspaces: string[];
  last_used_at: string | null;
}
export type Suggestion = { id: number; why: string } & (
  | { kind: "audience"; fields: AudienceFields }
  | { kind: "fact"; fields: { kind: FactKind; text: string } }
  | { kind: "instruction"; fields: { text: string } }
);

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** An email on its way out, or one that didn't make it. */
export interface Send {
  id: number;
  item: number;
  kind: "first" | "follow_up";
  status: "proposed" | "planned" | "sending" | "sent" | "failed" | "cancelled";
  name: string;
  company: string;
  email: string;
  subject: string;
  body: string;
  send_at: string | null;
  sent_at: string | null;
  not_before: string | null;
  bounced: boolean;
  by_agent: boolean;
  note: string;
}
export interface MailboxSettings {
  daily_limit: number;
  timezone: string;
  from_hour: number;
  to_hour: number;
  weekends: boolean;
  paused: boolean;
}
export interface Mailbox extends MailboxSettings {
  email: string;
  /** Someone's own Gmail, not a company's. */
  personal: boolean;
  mode: "ask" | "auto";
  problem: string;
  /** Google asked us to slow down. */
  resting: boolean;
  most: number;
  today: number;
  today_used: number;
  records_missing: string[];
}
export interface Sending {
  available: boolean;
  /** Why they can't use it. Empty when they can. */
  blocked: string;
  mailbox: Mailbox | null;
  proposed: Send[];
  planned: Send[];
  recent: Send[];
}
export interface Scheduled {
  planned: number;
  problems: string[];
  send_at: string | null;
}

function messageOf(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  // A list means a field didn't pass, which the form normally catches first.
  if (Array.isArray(detail)) {
    const field = String(detail[0]?.loc?.at(-1) ?? "form").replaceAll("_", " ");
    return `Check the ${field} and try again.`;
  }
  return "Something went wrong. Try again.";
}

export async function call<T>(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("You seem to be offline. Try again.", 0);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(messageOf(data), response.status);
  return data as T;
}
