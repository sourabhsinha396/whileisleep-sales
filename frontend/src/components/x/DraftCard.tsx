"use client";

import { ArrowUpRight, ExternalLink } from "lucide-react";
import { useId, useState } from "react";
import { toast } from "sonner";

import { ago } from "@/components/reddit/PostRow";
import { PostText } from "@/components/shell/PostText";
import { PostAvatar } from "@/components/x/PostCard";
import { count } from "@/components/youtube/VideoCard";
import { call, type XDraft, type XDraftStatus } from "@/lib/api";
import { useChange, useTick } from "@/lib/query";

const LIMIT = 280;
/** X's own page for writing a post, filled in. They press Post there. */
export function composer(draft: XDraft, text: string) {
  const fields = new URLSearchParams({ text });
  if (draft.is_reply) fields.set("in_reply_to", draft.source_id);
  return `https://x.com/intent/post?${fields}`;
}

export function DraftCard({
  workspaceKey,
  draft,
}: {
  workspaceKey: string;
  draft: XDraft;
}) {
  const id = useId();
  const [text, setText] = useState(draft.text);
  const { mutate, isPending } = useChange(
    workspaceKey,
    (change: { text?: string; status?: XDraftStatus }) =>
      call("POST", `/workspaces/${workspaceKey}/x/drafts/${draft.id}`, change),
  );
  const tick = useTick(workspaceKey);
  const left = LIMIT - text.trim().length;
  const ready = Boolean(text.trim());
  const save = () => {
    if (ready && text.trim() !== draft.text) mutate({ text });
  };
  const remove = () => {
    mutate({ status: "removed" });
    toast("Removed", {
      action: { label: "Undo", onClick: () => mutate({ status: "waiting" }) },
    });
  };
  return (
    <article className="shadow-card rounded-2xl bg-card p-5">
      {draft.source_id ? <Source draft={draft} /> : null}
      <div className={draft.source_id ? "sm:pl-12" : ""}>
        <label htmlFor={id} className="mb-2 block text-sm font-semibold">
          {draft.is_reply ? "Your reply" : "Your post"}
        </label>
        <textarea
          id={id}
          value={text}
          maxLength={4000}
          onChange={(event) => setText(event.target.value)}
          onBlur={save}
          className="field-sizing-content min-h-24 w-full resize-none rounded-xl border border-input bg-background px-4 py-3 text-[15px] leading-relaxed outline-none focus:border-primary focus:ring-3 focus:ring-primary/15"
        />
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {ready ? (
            <a
              href={composer(draft, text)}
              target="_blank"
              rel="noreferrer"
              onClick={() => {
                save();
                // The closest we get to seeing that they replied.
                if (draft.is_reply) tick.mutate({ step: "reply", done: true });
              }}
              className="btn btn-primary"
            >
              <ExternalLink aria-hidden="true" />
              {draft.is_reply ? "Reply on X" : "Post on X"}
            </a>
          ) : null}
          <button
            type="button"
            disabled={isPending}
            onClick={remove}
            className="btn btn-quiet"
          >
            Remove
          </button>
          <span
            className={`ml-auto text-[13px] tabular-nums ${left < 0 ? "text-warning" : "text-muted-foreground"}`}
          >
            {left < 0
              ? `${-left} over 280, which needs X Premium`
              : `${left} left`}
          </span>
        </div>
      </div>
    </article>
  );
}

/** The post it answers, above it as on X, with a line from one to the other. */
function Source({ draft }: { draft: XDraft }) {
  const { post } = draft;
  const handle = post?.handle || draft.source_handle;
  const url =
    post?.url ?? `https://x.com/${handle || "i"}/status/${draft.source_id}`;
  return (
    <div className="flex gap-3">
      <div className="flex flex-col items-center max-sm:hidden">
        <PostAvatar url={post?.avatar_url} />
        {draft.is_reply ? (
          <span className="my-2 w-0.5 flex-1 bg-border" />
        ) : null}
      </div>
      <div className="min-w-0 flex-1 pb-5">
        <div className="mb-1 flex min-h-9 items-center gap-3 text-[13px] text-muted-foreground">
          <p className="min-w-0 flex-1 truncate">
            <span className="text-sm font-semibold text-foreground">
              {post?.author || (handle ? `@${handle}` : "Post on X")}
            </span>
            {post ? ` · ${ago(post.published_at)}` : ""}
          </p>
          <a
            href={url}
            target="_blank"
            rel="noreferrer"
            className="flex shrink-0 items-center gap-1 hover:text-foreground"
          >
            View on X
            <ArrowUpRight className="size-3.5" aria-hidden="true" />
          </a>
        </div>
        {post ? (
          <>
            <PostText text={post.text} />
            <p className="mt-1.5 text-[13px] text-muted-foreground">
              {count(post.views)} views · {count(post.likes)} likes ·{" "}
              {count(post.replies)} {post.replies === 1 ? "reply" : "replies"}
            </p>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">
            We keep posts for a month, so this one is only on X now.
          </p>
        )}
      </div>
    </div>
  );
}
