"use client";

import { CalendarCheck, Copy, Mail } from "lucide-react";
import { toast } from "sonner";

import { dayOf, mailto } from "@/components/outreach/text";
import { useSaved } from "@/components/outreach/useSaved";
import { call, type Item } from "@/lib/api";
import { useOutcome } from "@/lib/query";

export const KIND: Record<Exclude<Item["reply_kind"], "">, string> = {
  interested: "Interested",
  question: "Has a question",
  objection: "Has a doubt",
  wrong_person: "Wrong person",
};

/** What they answered, and the answer to send back by hand. */
export function Reply({
  workspaceKey,
  item,
}: {
  workspaceKey: string;
  item: Item;
}) {
  const { record, pending } = useOutcome(workspaceKey);
  const { draft, setDraft, save } = useSaved(item.answer, (answer) =>
    call("PUT", `/workspaces/${workspaceKey}/outreach/${item.id}/answer`, {
      answer,
    }),
  );
  const subject = /^re:/i.test(item.subject)
    ? item.subject
    : `Re: ${item.subject}`;
  return (
    <section className="shadow-card rounded-2xl bg-card px-5 py-4 text-sm leading-relaxed">
      <p className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">They replied</span>
        {item.reply_kind ? (
          <span className="rounded-full bg-primary-soft px-2 py-0.5 text-xs font-semibold text-primary">
            {KIND[item.reply_kind]}
          </span>
        ) : null}
        {item.meeting_at ? (
          <span className="ml-auto flex items-center gap-1.5 text-muted-foreground">
            <CalendarCheck className="size-4" aria-hidden="true" />
            Meeting booked {dayOf(item.meeting_at)}
          </span>
        ) : null}
      </p>
      {item.reply_said ? (
        <p className="mt-1 text-muted-foreground">{item.reply_said}</p>
      ) : null}
      <label className="mt-3 block">
        <span className="sr-only">Your answer</span>
        <textarea
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          rows={draft ? 6 : 3}
          placeholder="Your answer. Your agent drafts one here when it sees their reply."
          className="w-full resize-y rounded-xl border bg-transparent px-3 py-2 leading-relaxed outline-none focus-visible:border-primary"
        />
      </label>
      <div className="mt-2 flex flex-wrap gap-2">
        {draft.trim() ? (
          <>
            <a
              href={mailto(item, subject, draft)}
              onClick={() => void save().catch(() => {})}
              className="btn btn-plain"
            >
              <Mail aria-hidden="true" />
              Open in mail
            </a>
            <button
              type="button"
              className="btn btn-quiet"
              onClick={() =>
                navigator.clipboard.writeText(draft).then(() => toast("Copied"))
              }
            >
              <Copy aria-hidden="true" />
              Copy
            </button>
          </>
        ) : null}
        {item.meeting_at ? null : (
          <button
            type="button"
            disabled={pending}
            onClick={() => record(item.id, "meeting")}
            className="btn btn-quiet ml-auto"
          >
            <CalendarCheck aria-hidden="true" />
            Meeting booked
          </button>
        )}
      </div>
    </section>
  );
}
