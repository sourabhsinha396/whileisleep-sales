"use client";

import { Check, ChevronDown, Copy, ExternalLink } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { RedditMark } from "@/components/reddit/RedditMark";
import { PostText } from "@/components/shell/PostText";
import { call, type PostStatus, type RedditPost } from "@/lib/api";
import { useChange } from "@/lib/query";

/** "5h ago", "2d ago" */
export function ago(when: string, now = Date.now()) {
  const hours = Math.floor((now - new Date(when).getTime()) / 3_600_000);
  if (hours < 1) return "just now";
  return hours < 24 ? `${hours}h ago` : `${Math.floor(hours / 24)}d ago`;
}

/** A post in the list. Opened, it shows what they asked, and the reply under it. */
export function PostRow({
  workspaceKey,
  post,
  rules,
  open,
  onToggle,
  onFinish,
}: {
  workspaceKey: string;
  post: RedditPost;
  rules: string;
  open: boolean;
  onToggle: () => void;
  onFinish: (status: PostStatus) => void;
}) {
  const [reply, setReply] = useState(post.reply);
  const [opened, setOpened] = useState(false);
  const saved = useRef(post.reply);
  const { mutateAsync } = useChange(workspaceKey, (text: string) =>
    call("PUT", `/workspaces/${workspaceKey}/reddit/posts/${post.id}/reply`, {
      reply: text,
    }),
  );
  const save = async () => {
    if (reply === saved.current) return true;
    const before = saved.current;
    saved.current = reply;
    try {
      await mutateAsync(reply);
      return true;
    } catch (error) {
      saved.current = before;
      toast.error(`Your changes weren't saved. ${(error as Error).message}`);
      return false;
    }
  };
  const finish = async (status: PostStatus) => {
    if (await save()) onFinish(status);
  };
  const ready = Boolean(reply.trim());
  const body = post.body.replace(/\n[\s\u200b]*\n/g, "\n\n").trim();
  const copyAndOpen = async () => {
    // Opened first: a browser may block a window that opens after waiting.
    window.open(post.url, "_blank", "noopener");
    setOpened(true);
    if (!ready) return;
    try {
      await navigator.clipboard.writeText(reply);
      toast.success("Reply copied. Paste it under the post.");
    } catch {
      toast.error("Your browser didn't allow copying.");
    }
    save();
  };

  return (
    <article>
      <h3>
        <button
          type="button"
          aria-expanded={open}
          onClick={onToggle}
          className="flex w-full items-start gap-3 px-5 py-4 text-left hover:bg-muted/40"
        >
          <RedditMark className="mt-0.5 size-9 shrink-0" />
          <span className="min-w-0 flex-1">
            <span className="block text-[15px] leading-snug font-semibold">
              {post.title}
            </span>
            <span className="mt-1 block text-[13px] text-muted-foreground">
              r/{post.subreddit} · {ago(post.posted_at)} · {post.comments}{" "}
              comment
              {post.comments === 1 ? "" : "s"}
            </span>
          </span>
          <ChevronDown
            aria-hidden="true"
            className={`mt-1 size-4 shrink-0 text-muted-foreground transition-transform ${open ? "rotate-180" : ""}`}
          />
        </button>
      </h3>
      {open ? (
        <div className="flex gap-3 px-5 pb-5">
          {/* From the question down to the reply, as on Reddit. */}
          <span className="flex w-9 shrink-0 justify-center max-sm:hidden">
            <span className="w-0.5 rounded-full bg-border" />
          </span>
          <div className="min-w-0 flex-1">
            {body ? (
              <div className="pb-5">
                <PostText text={body} />
              </div>
            ) : null}
            <label
              htmlFor={`reply-${post.id}`}
              className="block text-sm font-semibold"
            >
              Your reply
            </label>
            <textarea
              id={`reply-${post.id}`}
              placeholder="Answer what they asked. Mention your product only if it's the honest answer."
              maxLength={5000}
              value={reply}
              onChange={(event) => setReply(event.target.value)}
              onBlur={save}
              className="mt-1.5 field-sizing-content min-h-24 w-full resize-none rounded-xl border border-input bg-background px-4 py-3 text-[15px] leading-relaxed outline-none focus:border-primary focus:ring-3 focus:ring-primary/15"
            />
            {rules ? (
              <p className="mt-2 text-[13px] text-muted-foreground">
                <span className="font-medium text-foreground">
                  Rules of r/{post.subreddit}:{" "}
                </span>
                {rules}
              </p>
            ) : null}
            <div className="mt-4 flex flex-wrap items-center gap-2">
              {opened ? (
                <>
                  <button
                    type="button"
                    onClick={() => finish("replied")}
                    className="btn btn-primary"
                  >
                    <Check aria-hidden="true" />I posted it
                  </button>
                  <button
                    type="button"
                    onClick={copyAndOpen}
                    className="btn btn-plain"
                  >
                    {ready ? "Copy again" : "Open again"}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={copyAndOpen}
                  className="btn btn-primary"
                >
                  {ready ? (
                    <Copy aria-hidden="true" />
                  ) : (
                    <ExternalLink aria-hidden="true" />
                  )}
                  {ready ? "Copy reply and open Reddit" : "Open on Reddit"}
                </button>
              )}
              <button
                type="button"
                onClick={() => finish("skipped")}
                className="btn btn-quiet"
              >
                Skip
              </button>
            </div>
            <p className="mt-3 text-[13px] text-muted-foreground">
              {opened
                ? "Posted it? Then we move it to Replied."
                : ready
                  ? "Reddit opens in a new tab. Paste your reply under the post."
                  : "Write a reply here, or answer right on Reddit."}
            </p>
          </div>
        </div>
      ) : null}
    </article>
  );
}
