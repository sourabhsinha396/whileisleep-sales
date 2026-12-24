"use client";

import {
  Check,
  ChevronDown,
  Copy,
  ExternalLink,
  MessageSquareReply,
  Sparkles,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { dayOf } from "@/components/outreach/text";
import { useSaved } from "@/components/outreach/useSaved";
import { call, type Item, type LinkedInDraft } from "@/lib/api";
import { useChange, useOutcome } from "@/lib/query";

/** What a free LinkedIn account may put in a request to connect. */
const NOTE = 200;
const BOX =
  "field-sizing-content w-full resize-none rounded-xl bg-muted/60 px-4 py-3 text-sm leading-relaxed outline-none placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-primary";

const reachedOn = (item: Item) =>
  Boolean(item.linkedin_at || item.linkedin_messaged_at);

/** Whether there is anything to do or see for them on LinkedIn. */
export const hasLinkedIn = (item: Item) =>
  Boolean(item.linkedin) &&
  (reachedOn(item) ||
    !["replied", "not_interested", "skipped"].includes(item.status));

export function LinkedIn(props: {
  workspaceKey: string;
  item: Item;
  onDone: () => void;
}) {
  const { item } = props;
  if (!hasLinkedIn(item)) return null;
  if (!["lead", "no_email", "waiting", "finding", "sent"].includes(item.status))
    return <Said item={item} />;
  return (
    <section
      aria-label="LinkedIn"
      className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-5"
    >
      <Steps
        // What they wrote for us to save is new after we write one.
        key={`${item.linkedin_at}${item.linkedin_messaged_at}`}
        {...props}
      />
    </section>
  );
}

function Steps({
  workspaceKey,
  item,
  onDone,
}: {
  workspaceKey: string;
  item: Item;
  onDone: () => void;
}) {
  const url = `/workspaces/${workspaceKey}/outreach/${item.id}/linkedin`;
  const { draft, setDraft, setSaved, save } = useSaved<LinkedInDraft>(
    { note: item.linkedin_note, message: item.linkedin_message },
    (now) => call<Item>("PUT", url, now),
  );
  const { record, pending } = useOutcome(workspaceKey);
  const write = useChange(workspaceKey, async () => {
    const written = await call<Item>("POST", `${url}/write`);
    setSaved({
      note: written.linkedin_note,
      message: written.linkedin_message,
    });
  });
  const [opened, setOpened] = useState(false);

  const asked = item.linkedin_at;
  const messaged = item.linkedin_messaged_at;
  const text = asked
    ? [
        draft.message.trim(),
        // Icypeas asks for both in the first real message.
        draft.message.trim() && item.source_note
          ? `${item.source_note} Not relevant? Just say so.`
          : "",
      ]
        .filter(Boolean)
        .join("\n\n")
    : draft.note.trim();

  const finish = async (
    action: "connected" | "messaged" | "replied" | "not_interested",
  ) => {
    try {
      await save();
    } catch {
      return;
    }
    onDone();
    record(item.id, action);
  };
  const copyAndOpen = async () => {
    // Opened first: a browser may block a window that opens after waiting.
    window.open(item.linkedin, "_blank", "noopener");
    setOpened(true);
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      toast.success(
        asked
          ? "Message copied. Paste it on LinkedIn."
          : "Note copied. Choose Connect, then Add a note.",
      );
    } catch {
      toast.error("Your browser didn't allow copying.");
    }
  };

  const message = (
    <textarea
      aria-label="LinkedIn message"
      placeholder="One problem you solve, and one easy question"
      maxLength={2000}
      value={draft.message}
      onChange={(e) => setDraft({ ...draft, message: e.target.value })}
      className={`${BOX} min-h-24`}
    />
  );

  return (
    <>
      {messaged ? (
        <>
          <Texts item={item} />
          <p className="text-[13px] text-muted-foreground">
            When they answer, tell us here.
          </p>
        </>
      ) : asked ? (
        <>
          <p className="text-sm text-muted-foreground">
            You asked to connect on {dayOf(asked)}. LinkedIn tells you when they
            accept. Then send this:
          </p>
          {message}
          {item.source_note ? (
            <p className="px-1 text-[13px] text-muted-foreground">
              {item.source_note} Not relevant? Just say so.
            </p>
          ) : null}
        </>
      ) : (
        <>
          <div>
            <textarea
              aria-label="LinkedIn note"
              placeholder={`Hi ${item.name.split(" ")[0]}, say why you'd like to connect`}
              maxLength={NOTE}
              value={draft.note}
              onChange={(e) => setDraft({ ...draft, note: e.target.value })}
              className={`${BOX} min-h-20`}
            />
            <p className="mt-1.5 flex justify-between gap-4 px-1 text-[13px] text-muted-foreground">
              <span>Goes with your request to connect.</span>
              <span className="tabular-nums">
                {draft.note.length}/{NOTE}
              </span>
            </p>
          </div>
          {draft.message || item.linkedin_message ? (
            <details className="group/message">
              <summary className="flex cursor-pointer list-none items-center gap-1.5 px-1 text-sm font-medium [&::-webkit-details-marker]:hidden">
                Message for when they accept
                <ChevronDown
                  className="size-4 text-muted-foreground transition-transform group-open/message:rotate-180"
                  aria-hidden="true"
                />
              </summary>
              <div className="mt-2">{message}</div>
            </details>
          ) : null}
        </>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {messaged ? null : (
          <>
            {!asked && !draft.note && !draft.message ? (
              <button
                type="button"
                disabled={write.isPending}
                onClick={() => write.mutate(undefined)}
                className="btn btn-primary"
              >
                <Sparkles aria-hidden="true" />
                {write.isPending ? "Writing" : "Write it for me"}
              </button>
            ) : null}
            <button
              type="button"
              onClick={copyAndOpen}
              className={`btn ${text && !opened ? "btn-primary" : "btn-plain"}`}
            >
              {text ? (
                <Copy aria-hidden="true" />
              ) : (
                <ExternalLink aria-hidden="true" />
              )}
              {!text
                ? "Open LinkedIn"
                : opened
                  ? "Copy again"
                  : asked
                    ? "Copy message and open LinkedIn"
                    : "Copy note and open LinkedIn"}
            </button>
            {opened || asked ? (
              <button
                type="button"
                disabled={pending}
                onClick={() => finish(asked ? "messaged" : "connected")}
                className={`btn ${opened ? "btn-primary" : "btn-plain"}`}
              >
                <Check aria-hidden="true" />I sent it
              </button>
            ) : null}
          </>
        )}
        {(asked || messaged) && item.status !== "sent" ? (
          <>
            <button
              type="button"
              disabled={pending}
              onClick={() => finish("replied")}
              className={`btn ${messaged ? "btn-plain" : "btn-quiet"}`}
            >
              <MessageSquareReply aria-hidden="true" />
              They replied
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => finish("not_interested")}
              className="btn btn-quiet"
            >
              Not interested
            </button>
          </>
        ) : null}
      </div>
      {asked || messaged ? null : (
        <p className="text-[13px] text-muted-foreground">
          You send it yourself, so your account stays safe. Free LinkedIn
          accounts only get a few notes a month. After that, connect without
          one: the message still works.
        </p>
      )}
    </>
  );
}

/** What was sent there. */
function Said({ item }: { item: Item }) {
  return (
    <section
      aria-label="LinkedIn"
      className="shadow-card flex flex-col gap-4 rounded-2xl bg-card p-5"
    >
      <Texts item={item} />
    </section>
  );
}

function Texts({ item }: { item: Item }) {
  const texts: [string, string | null, string][] = [
    ["Asked to connect", item.linkedin_at, item.linkedin_note],
    ["Sent a message", item.linkedin_messaged_at, item.linkedin_message],
  ];
  return texts.map(([label, at, text]) =>
    at ? (
      <div key={label} className="text-sm leading-relaxed">
        <p className="text-muted-foreground">
          {label}, {dayOf(at)}
        </p>
        {text ? <p className="mt-1 whitespace-pre-line">{text}</p> : null}
      </div>
    ) : null,
  );
}
