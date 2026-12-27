"use client";

import {
  ArrowUpRight,
  Check,
  ChevronDown,
  Clock,
  Copy,
  ExternalLink,
  Lock,
  Mail,
  MessageSquareReply,
  Search,
  Send as SendIcon,
  Undo2,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { hasLinkedIn, LinkedIn } from "@/components/outreach/LinkedIn";
import { LinkedInMark } from "@/components/outreach/LinkedInMark";
import { Reply } from "@/components/outreach/Reply";
import {
  dayOf,
  EMAIL_NOTE,
  gmailLink,
  mailto,
  REASONS,
  titleOf,
  withFooter,
} from "@/components/outreach/text";
import { useSaved } from "@/components/outreach/useSaved";
import { Avatar } from "@/components/shell/Avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSub,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  type Action,
  call,
  type Draft,
  type Item,
  type SkipReason,
} from "@/lib/api";
import {
  saveDraft,
  useChange,
  useOutcome,
  useOutreach,
  useSchedule,
  useSending,
  useWorkspace,
} from "@/lib/query";

interface Props {
  workspaceKey: string;
  item: Item;
  footer: string;
  hasAddress: boolean;
  onDone: () => void;
  /** Off while they look at the LinkedIn tab, so that a shortcut doesn't send an email they can't see. */
  active?: boolean;
}

export function ItemDetail(given: Props) {
  const { item } = given;
  const props: Props = {
    ...given,
    footer:
      item.status === "waiting" && item.source_note
        ? [item.source_note, given.footer].filter(Boolean).join("\n")
        : given.footer,
  };
  const [tab, setTab] = useState<"email" | "linkedin">("email");
  const both = hasLinkedIn(item);
  const email = !both || tab === "email";
  props.active = email;
  return (
    <article className="mx-auto flex max-w-2xl flex-col gap-4">
      <Person item={item} />
      {both ? (
        <div
          role="tablist"
          aria-label="Where to write"
          className="flex gap-1.5"
        >
          {(
            [
              ["email", "Email", Mail],
              ["linkedin", "LinkedIn", LinkedInMark],
            ] as const
          ).map(([value, label, Icon]) => (
            <button
              key={value}
              type="button"
              role="tab"
              aria-selected={tab === value}
              onClick={() => setTab(value)}
              className={`btn ${tab === value ? "bg-primary-soft font-semibold! text-primary" : "btn-quiet"}`}
            >
              <Icon className="size-4" aria-hidden="true" />
              {label}
            </button>
          ))}
        </div>
      ) : null}
      {/* Both stay on the page, so that nothing typed is lost by looking at the other. */}
      <div hidden={!email} className="flex flex-col gap-4">
        {item.problems.length ? (
          <ul
            role="alert"
            className="rounded-2xl border border-amber-500/40 bg-amber-500/10 px-5 py-3 text-sm leading-relaxed"
          >
            {item.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        ) : null}
        {item.status === "waiting" ? (
          item.email_hidden ? (
            <Hidden {...props} />
          ) : (
            <Compose {...props} />
          )
        ) : item.status === "finding" ? (
          <p className="shadow-card rounded-2xl bg-card p-5 text-sm text-muted-foreground">
            Looking for an address at {item.domain}. This takes up to a minute.
          </p>
        ) : item.status === "lead" ? (
          <Lead {...props} />
        ) : item.status === "no_email" ? (
          <NotFound {...props} />
        ) : item.follow_up_due ? (
          <FollowUp {...props} />
        ) : (
          <Finished {...props} />
        )}
      </div>
      {both ? (
        <div hidden={email}>
          <LinkedIn
            workspaceKey={given.workspaceKey}
            item={item}
            onDone={given.onDone}
          />
        </div>
      ) : null}
    </article>
  );
}

function Person({ item }: { item: Item }) {
  const about = item.reason || item.about;
  return (
    <header className="flex flex-col gap-4">
      <div className="flex items-center gap-3.5">
        <Avatar name={titleOf(item)} size={48} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h2 className="truncate text-lg font-bold tracking-tight">
              {titleOf(item)}
            </h2>
            {item.linkedin ? (
              <a
                href={item.linkedin}
                target="_blank"
                rel="noreferrer"
                aria-label="LinkedIn"
                title="Open their LinkedIn"
                className="flex shrink-0 items-center gap-0.5 rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <LinkedInMark className="size-5" />
                <ArrowUpRight className="size-4" aria-hidden="true" />
              </a>
            ) : null}
          </div>
          <p className="flex flex-wrap items-center gap-x-1.5 text-sm text-muted-foreground">
            {[
              item.role,
              item.name ? item.company : "",
              item.company_size
                ? `${item.company_size.toLocaleString("en")} ${item.company_size === 1 ? "person" : "people"}`
                : "",
              item.country,
            ]
              .filter(Boolean)
              .map((part) => (
                <span key={part}>{part} ·</span>
              ))}
            <a
              href={`https://${item.domain}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 hover:text-foreground"
            >
              {item.domain}
              <ExternalLink className="size-3" aria-hidden="true" />
            </a>
          </p>
        </div>
      </div>
      {about ? (
        <p className="rounded-xl bg-primary-soft px-4 py-3 text-sm leading-relaxed">
          {item.audience ? (
            <span className="font-semibold">{item.audience}. </span>
          ) : null}
          {about}
        </p>
      ) : null}
    </header>
  );
}

const useDraft = (workspaceKey: string, item: Item) =>
  useSaved<Draft>(
    { subject: item.subject, body: item.body, follow_up: item.follow_up },
    (draft) => saveDraft(workspaceKey, item.id, draft),
  );

async function copy(value: string, what: string) {
  try {
    await navigator.clipboard.writeText(value);
    toast.success(`${what} copied`);
  } catch {
    toast.error("Your browser didn't allow copying.");
  }
}

/** Single letters, except while typing or in a menu. */
function useShortcuts(keys: Record<string, () => void>, active = true) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (event.metaKey || event.ctrlKey || event.altKey || event.repeat)
        return;
      if (target.closest("input, textarea, select, [role=menu], [role=dialog]"))
        return;
      if (active) keys[event.key]?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });
}

const FIELD =
  "w-full bg-transparent px-5 text-sm outline-none placeholder:text-muted-foreground/70";

function Compose({
  workspaceKey,
  item,
  footer,
  hasAddress,
  onDone,
  active,
}: Props) {
  const { draft, setDraft, save } = useDraft(workspaceKey, item);
  const [opened, setOpened] = useState(false);
  const { record, pending } = useOutcome(workspaceKey);
  const finish = async (
    action: Exclude<Action, "undo">,
    reason?: SkipReason,
  ) => {
    try {
      await save();
    } catch {
      return;
    }
    onDone();
    record(item.id, action, reason);
  };

  const {
    mailbox,
    pending: scheduling,
    send,
  } = useSender(workspaceKey, onDone);
  const full = withFooter(draft.body, footer);
  const { data: workspace } = useWorkspace(workspaceKey);
  const from = workspace?.sender_email ?? "";
  const gmail = workspace?.mail_app === "gmail";
  const ready = Boolean(draft.subject.trim() && draft.body.trim());
  useShortcuts(
    {
      c: () => ready && copy(full, "Email"),
      d: () => ready && finish("sent"),
      s: () => finish("skip"),
    },
    active,
  );

  return (
    <>
      <section
        aria-label="Email"
        className="shadow-card overflow-hidden rounded-2xl bg-card focus-within:shadow-[0_0_0_2px_var(--primary)]"
      >
        <div className="flex flex-wrap items-center gap-x-2 border-b px-5 py-3 text-sm">
          <span className="text-muted-foreground">To</span>
          <button
            type="button"
            title="Copy address"
            onClick={() => copy(item.email, "Address")}
            className="font-medium hover:text-primary"
          >
            {item.email}
          </button>
          <span className="ml-auto text-xs text-muted-foreground">
            {item.source_url && item.email_status === "published" ? (
              <a
                href={item.source_url}
                target="_blank"
                rel="noreferrer"
                className="hover:text-foreground"
              >
                {EMAIL_NOTE.published}
              </a>
            ) : (
              EMAIL_NOTE[item.email_status]
            )}
          </span>
        </div>
        <input
          aria-label="Subject"
          placeholder="Subject"
          maxLength={300}
          value={draft.subject}
          onChange={(e) => setDraft({ ...draft, subject: e.target.value })}
          className={`${FIELD} h-12 border-b font-semibold`}
        />
        <textarea
          aria-label="Message"
          placeholder={`Hi${item.name ? ` ${item.name.split(" ")[0]}` : ""},\n\nStart with something about ${item.company || "them"}`}
          maxLength={4000}
          value={draft.body}
          onChange={(e) => setDraft({ ...draft, body: e.target.value })}
          className={`${FIELD} field-sizing-content min-h-52 resize-none pt-4 pb-3 leading-relaxed`}
        />
        <div className="px-5 pb-4 text-[13px] leading-relaxed text-muted-foreground">
          <p className="whitespace-pre-line">{footer}</p>
          {hasAddress ? null : (
            <Link
              href={`/w/${workspaceKey}/product?tab=sender`}
              className="mt-1 inline-block font-medium text-warning hover:underline"
            >
              Add your postal address. Many countries require it.
            </Link>
          )}
        </div>
      </section>

      {draft.follow_up || item.follow_up ? (
        <details className="shadow-card group rounded-2xl bg-card">
          <summary className="flex cursor-pointer list-none items-center justify-between px-5 py-3.5 text-sm font-medium">
            Follow-up, if they don't answer
            <ChevronDown
              className="size-4 text-muted-foreground transition-transform group-open:rotate-180"
              aria-hidden="true"
            />
          </summary>
          <textarea
            aria-label="Follow-up"
            maxLength={2000}
            value={draft.follow_up}
            onChange={(e) => setDraft({ ...draft, follow_up: e.target.value })}
            className={`${FIELD} field-sizing-content min-h-16 resize-none pb-4 leading-relaxed`}
          />
        </details>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {mailbox ? (
          <button
            type="button"
            disabled={!ready || scheduling}
            onClick={() =>
              send(save, {
                item: item.id,
                subject: draft.subject,
                body: draft.body,
              })
            }
            className="btn btn-primary"
          >
            <SendIcon aria-hidden="true" />
            Send
          </button>
        ) : null}
        {ready ? (
          <a
            href={
              gmail
                ? gmailLink(item, draft.subject, full, from)
                : mailto(item, draft.subject, full)
            }
            {...(gmail ? { target: "_blank", rel: "noreferrer" } : {})}
            onClick={() => setOpened(true)}
            className={`btn ${mailbox ? "btn-quiet" : opened ? "btn-plain" : "btn-primary"}`}
          >
            <Mail aria-hidden="true" />
            {gmail ? "Open in Gmail" : "Open in email"}
          </a>
        ) : null}
        <button
          type="button"
          disabled={!ready || pending}
          onClick={() => finish("sent")}
          className={`btn ${mailbox ? "btn-quiet" : opened ? "btn-primary" : "btn-plain"}`}
        >
          <Check aria-hidden="true" />I sent it
        </button>
        <button
          type="button"
          disabled={!ready}
          onClick={() => copy(full, "Email")}
          className="btn btn-quiet"
        >
          <Copy aria-hidden="true" />
          Copy
        </button>
        <span className="ml-auto flex gap-1">
          {item.can_postpone ? (
            <button
              type="button"
              disabled={pending}
              onClick={() => finish("later")}
              className="btn btn-quiet"
            >
              <Clock aria-hidden="true" />
              Later
            </button>
          ) : null}
          <Skip disabled={pending} onPick={(r) => finish("skip", r)} />
        </span>
      </div>
      {from && !gmail && !mailbox ? (
        <p className="text-[13px] text-muted-foreground">
          Send it from {from}.
        </p>
      ) : null}
      <SenderNote workspaceKey={workspaceKey} />
    </>
  );
}

function FollowUp({ workspaceKey, item, footer, onDone, active }: Props) {
  const { draft, setDraft, save } = useDraft(workspaceKey, item);
  const [copied, setCopied] = useState(false);
  const { record, pending } = useOutcome(workspaceKey);
  const finish = async (action: Exclude<Action, "undo">) => {
    try {
      await save();
    } catch {
      return;
    }
    onDone();
    record(item.id, action);
  };
  const {
    mailbox,
    pending: scheduling,
    send,
  } = useSender(workspaceKey, onDone);
  const ready = Boolean(draft.follow_up.trim());
  const full = withFooter(draft.follow_up, footer);
  const copyIt = () => {
    setCopied(true);
    copy(full, "Follow-up");
  };
  useShortcuts(
    {
      c: () => ready && copyIt(),
      d: () => ready && finish("followed_up"),
    },
    active,
  );
  return (
    <>
      <Thread item={item} />
      <section
        aria-label="Follow-up"
        className="shadow-card overflow-hidden rounded-2xl bg-card focus-within:shadow-[0_0_0_2px_var(--primary)]"
      >
        <p className="border-b px-5 py-3 text-sm text-muted-foreground">
          {mailbox
            ? "It goes out as a reply to your first email, so they see both."
            : "Reply to the email you sent, so they see both."}
        </p>
        <textarea
          aria-label="Follow-up message"
          placeholder="Add one new thing: an answer, an example or a simpler question"
          maxLength={2000}
          value={draft.follow_up}
          onChange={(e) => setDraft({ ...draft, follow_up: e.target.value })}
          className={`${FIELD} field-sizing-content min-h-32 resize-none pt-4 pb-3 leading-relaxed`}
        />
        <p className="px-5 pb-4 text-[13px] leading-relaxed whitespace-pre-line text-muted-foreground">
          {footer}
        </p>
      </section>
      <div className="flex flex-wrap items-center gap-2">
        {mailbox ? (
          <button
            type="button"
            disabled={!ready || scheduling}
            onClick={() =>
              send(save, {
                item: item.id,
                subject: "",
                body: draft.follow_up,
                nobody_answered: true,
              })
            }
            className="btn btn-primary"
          >
            <SendIcon aria-hidden="true" />
            Nobody answered, send it
          </button>
        ) : null}
        <button
          type="button"
          disabled={!ready}
          onClick={copyIt}
          className={`btn ${mailbox ? "btn-quiet" : copied ? "btn-plain" : "btn-primary"}`}
        >
          <Copy aria-hidden="true" />
          Copy
        </button>
        <button
          type="button"
          disabled={!ready || pending}
          onClick={() => finish("followed_up")}
          className={`btn ${mailbox ? "btn-quiet" : copied ? "btn-primary" : "btn-plain"}`}
        >
          <Check aria-hidden="true" />I sent it
        </button>
        <button
          type="button"
          disabled={pending}
          onClick={() => finish("replied")}
          className="btn btn-quiet"
        >
          <MessageSquareReply aria-hidden="true" />
          They replied
        </button>
        <span className="ml-auto flex gap-1">
          <button
            type="button"
            disabled={pending}
            onClick={() => finish("later")}
            className="btn btn-quiet"
          >
            <Clock aria-hidden="true" />
            Later
          </button>
          <DropdownMenu>
            <DropdownMenuTrigger
              disabled={pending}
              className="btn btn-quiet rounded-full"
            >
              Stop
              <ChevronDown aria-hidden="true" />
            </DropdownMenuTrigger>
            <DropdownMenuContent className="min-w-48 rounded-xl">
              <DropdownMenuItem onClick={() => finish("stop")}>
                Don't follow up
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => finish("not_interested")}>
                Not interested
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </span>
      </div>
    </>
  );
}

/** Sending from their own account, once one is connected. */
function useSender(workspaceKey: string, onDone: () => void) {
  const { data } = useSending(workspaceKey);
  const schedule = useSchedule(workspaceKey);
  return {
    // By hand on the free plan.
    mailbox: data?.blocked ? null : data?.mailbox,
    pending: schedule.isPending,
    send: async (
      save: () => Promise<void>,
      email: Parameters<typeof schedule.mutate>[0][number],
    ) => {
      try {
        await save();
      } catch {
        return;
      }
      onDone();
      schedule.mutate([email]);
    },
  };
}

function SenderNote({ workspaceKey }: { workspaceKey: string }) {
  const { data } = useSending(workspaceKey);
  if (!data || data.blocked) return null;
  const link = `/w/${workspaceKey}/outreach?tab=autopilot`;
  if (data.mailbox)
    return (
      <p className="text-[13px] text-muted-foreground">
        Send goes out from {data.mailbox.email}, at a quiet moment in your{" "}
        <Link href={link} className="text-primary hover:underline">
          sending hours
        </Link>
        .
      </p>
    );
  return data.available ? (
    <p className="text-[13px] text-muted-foreground">
      <Link href={link} className="text-primary hover:underline">
        Connect your Gmail
      </Link>{" "}
      and we send these for you, from your own address.
    </p>
  ) : null;
}

/** What went out so far. */
function Thread({ item }: { item: Item }) {
  return (
    <section className="shadow-card rounded-2xl bg-card">
      <p className="flex flex-wrap items-center gap-2 border-b px-5 py-3 text-sm">
        <span className="font-semibold">{LABEL[item.status]}</span>
        {item.sent_at ? (
          <span className="text-muted-foreground">{dayOf(item.sent_at)}</span>
        ) : null}
        <span className="ml-auto text-muted-foreground">{item.email}</span>
      </p>
      {item.body ? (
        <div className="px-5 py-4 text-sm leading-relaxed">
          <p className="mb-3 font-semibold">{item.subject}</p>
          <p className="whitespace-pre-line">{item.body}</p>
        </div>
      ) : (
        <p className="px-5 py-4 text-sm text-muted-foreground">
          {item.note || "Nothing was written."}
        </p>
      )}
      {item.followed_up.map((text, i) => (
        <div
          // biome-ignore lint/suspicious/noArrayIndexKey: they never move
          key={i}
          className="border-t px-5 py-4 text-sm leading-relaxed"
        >
          <p className="mb-2 font-semibold">Follow-up {i + 1}</p>
          <p className="whitespace-pre-line">{text}</p>
        </div>
      ))}
    </section>
  );
}

function Skip({
  disabled,
  onPick,
}: {
  disabled: boolean;
  onPick: (reason: SkipReason) => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        disabled={disabled}
        className="btn btn-quiet rounded-full"
      >
        Skip
        <ChevronDown aria-hidden="true" />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-40 rounded-xl">
        {REASONS.map(([problem, reasons]) => (
          <DropdownMenuSub key={problem}>
            <DropdownMenuSubTrigger>{problem}</DropdownMenuSubTrigger>
            <DropdownMenuContent
              side="inline-end"
              align="start"
              className="min-w-40 rounded-xl"
            >
              {reasons.map(([value, label]) => (
                <DropdownMenuItem key={value} onClick={() => onPick(value)}>
                  {label}
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenuSub>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function Hidden({ workspaceKey, item, onDone }: Props) {
  const { record, pending } = useOutcome(workspaceKey);
  return (
    <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-5">
      <div className="flex items-center gap-3">
        <span className="grid size-9 place-items-center rounded-full bg-muted text-muted-foreground">
          <Lock className="size-4" aria-hidden="true" />
        </span>
        <div>
          <p className="font-mono text-sm">{item.email}</p>
          <p className="text-[13px] text-muted-foreground">
            Full addresses of people we found are part of the paid plan.
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2 border-t pt-4 text-sm text-muted-foreground">
        <span className="flex-1">Would you write to them?</span>
        <Skip
          disabled={pending}
          onPick={(reason) => {
            onDone();
            record(item.id, "skip", reason);
          }}
        />
      </div>
    </section>
  );
}

const useFindEmail = (workspaceKey: string, id: number) =>
  useChange(workspaceKey, () =>
    call<Item>("POST", `/workspaces/${workspaceKey}/outreach/${id}/find`),
  );

/** Someone we found. Their address is looked for when they ask, because that is what costs. */
function Lead({ workspaceKey, item, onDone }: Props) {
  const find = useFindEmail(workspaceKey, item.id);
  const { record, pending } = useOutcome(workspaceKey);
  const { data } = useOutreach(workspaceKey, "waiting");
  const left = data?.emails_left ?? 0;
  const price = data?.own_key
    ? "Runs on your own Icypeas key, and takes no credits."
    : data?.month
      ? `Takes ${data.email_credits} credits if we find it, and none if we don't.`
      : left
        ? `You can find ${left} more ${left === 1 ? "email" : "emails"} on the free plan. One we don't find doesn't count.`
        : "Finding more emails is part of the paid plan. You can upgrade in Settings.";
  return (
    <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-5">
      <div className="flex items-center gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-muted text-muted-foreground">
          {left ? (
            <Mail className="size-4" aria-hidden="true" />
          ) : (
            <Lock className="size-4" aria-hidden="true" />
          )}
        </span>
        <div className="text-sm">
          <p className="font-semibold">We haven't looked for their email yet</p>
          {data ? (
            <p className="mt-0.5 text-muted-foreground">{price}</p>
          ) : null}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={!left || find.isPending}
          onClick={() => find.mutate(undefined)}
          className="btn btn-primary"
        >
          <Search aria-hidden="true" />
          Find email
        </button>
        <span className="ml-auto">
          <Skip
            disabled={pending}
            onPick={(reason) => {
              onDone();
              record(item.id, "skip", reason);
            }}
          />
        </span>
      </div>
    </section>
  );
}

function NotFound({ workspaceKey, item, onDone }: Props) {
  const again = useFindEmail(workspaceKey, item.id);
  const { record, pending } = useOutcome(workspaceKey);
  const needsPlan = item.note.includes("paid plan");
  return (
    <section className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-5">
      <div className="text-sm">
        <p className="font-semibold">No address found</p>
        <p className="mt-1 text-muted-foreground">{item.note}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {needsPlan ? (
          <Link
            href={`/w/${workspaceKey}/settings`}
            className="btn btn-primary"
          >
            Upgrade
          </Link>
        ) : null}
        <button
          type="button"
          disabled={again.isPending}
          onClick={() => again.mutate(undefined)}
          className="btn btn-plain"
        >
          <Search aria-hidden="true" />
          Look again
        </button>
        <span className="ml-auto">
          <Skip
            disabled={pending}
            onPick={(reason) => {
              onDone();
              record(item.id, "skip", reason);
            }}
          />
        </span>
      </div>
    </section>
  );
}

const LABEL: Partial<Record<Item["status"], string>> = {
  sent: "Sent",
  replied: "Replied",
  not_interested: "Not interested",
  skipped: "Skipped",
};

function Finished({ workspaceKey, item, onDone }: Props) {
  const { record, pending } = useOutcome(workspaceKey);
  const { data } = useSending(workspaceKey);
  // We can't see their mailbox, so they tell us when one of ours came back.
  const ours = data?.recent?.some(
    (send) => send.item === item.id && send.status === "sent" && !send.bounced,
  );
  const bounce = useChange(workspaceKey, () =>
    call("POST", `/workspaces/${workspaceKey}/sending/bounced`, {
      item: item.id,
    }),
  );
  const act = (action: "replied" | "not_interested" | "stop") => {
    onDone();
    record(item.id, action);
  };
  return (
    <>
      {/* Someone who was only written to on LinkedIn never got an email. */}
      {item.sent_at || !(item.linkedin_at || item.linkedin_messaged_at) ? (
        <Thread item={item} />
      ) : (
        <p className="text-sm font-semibold">{LABEL[item.status]}</p>
      )}
      {item.status === "replied" ? (
        <Reply key={item.id} workspaceKey={workspaceKey} item={item} />
      ) : null}
      {item.follow_up_on ? (
        <section className="shadow-card rounded-2xl bg-card px-5 py-4 text-sm leading-relaxed">
          <p className="font-semibold">
            Follow up on {dayOf(item.follow_up_on)}, if they don't answer
          </p>
          {item.follow_up ? (
            <p className="mt-2 whitespace-pre-line">{item.follow_up}</p>
          ) : null}
        </section>
      ) : null}
      {item.status === "sent" || item.status === "replied" ? (
        <div className="flex flex-wrap gap-2">
          {item.status === "sent" ? (
            <button
              type="button"
              disabled={pending}
              onClick={() => act("replied")}
              className="btn btn-plain"
            >
              <MessageSquareReply aria-hidden="true" />
              They replied
            </button>
          ) : null}
          <button
            type="button"
            disabled={pending}
            onClick={() => act("not_interested")}
            className="btn btn-plain"
          >
            Not interested
          </button>
          {ours && item.status === "sent" ? (
            <button
              type="button"
              disabled={bounce.isPending}
              title="The address doesn't exist"
              onClick={() => bounce.mutate(undefined)}
              className="btn btn-quiet"
            >
              <Undo2 aria-hidden="true" />
              It came back
            </button>
          ) : null}
          {item.follow_up_on ? (
            <button
              type="button"
              disabled={pending}
              onClick={() => act("stop")}
              className="btn btn-quiet ml-auto"
            >
              Don't follow up
            </button>
          ) : null}
        </div>
      ) : null}
    </>
  );
}
