"use client";

import { ExternalLink, Reply } from "lucide-react";
import Image from "next/image";
import { useState } from "react";
import { toast } from "sonner";

import { ago } from "@/components/reddit/PostRow";
import { FormError, SubmitButton, TextArea } from "@/components/shell/fields";
import { PostText } from "@/components/shell/PostText";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { XMark } from "@/components/x/XMark";
import { count, times } from "@/components/youtube/VideoCard";
import { call, type XPost } from "@/lib/api";
import { useChange } from "@/lib/query";

export function PostCard({
  workspaceKey,
  post,
}: {
  workspaceKey: string;
  post: XPost;
}) {
  return (
    <article className="shadow-card flex gap-3 rounded-2xl bg-card px-5 py-4">
      <PostAvatar url={post.avatar_url} />
      <div className="min-w-0 flex-1">
        <header className="mb-1 flex min-h-9 items-center gap-3">
          <p className="min-w-0 flex-1 truncate text-[13px] text-muted-foreground">
            <span className="text-sm font-semibold text-foreground">
              {post.author || (post.handle ? `@${post.handle}` : "Post on X")}
            </span>
            {post.author && post.handle ? ` @${post.handle}` : ""}
            {post.followers === null
              ? ""
              : ` · ${count(post.followers)} followers`}{" "}
            · {ago(post.published_at)}
          </p>
          {post.times_usual ? (
            <span className="rounded-full bg-success px-2.5 py-1 text-xs font-bold text-white tabular-nums">
              {times(post.times_usual)}
            </span>
          ) : null}
        </header>
        <PostText text={post.text} />
        <footer className="mt-2 flex flex-wrap items-center gap-1">
          <p className="mr-auto text-[13px] text-muted-foreground">
            <span className="font-semibold text-foreground">
              {count(post.views)} views
            </span>
            {post.usual_views ? `, usually ${count(post.usual_views)}` : ""} ·{" "}
            {count(post.likes)} likes · {count(post.replies)}{" "}
            {post.replies === 1 ? "reply" : "replies"}
          </p>
          <div className="-ml-2.5 flex gap-1">
            <WriteReply workspaceKey={workspaceKey} post={post} />
            <a
              href={post.url}
              target="_blank"
              rel="noreferrer"
              className="btn btn-quiet h-8! px-2.5! text-[13px]!"
            >
              <ExternalLink aria-hidden="true" />
              View on X
            </a>
          </div>
        </footer>
      </div>
    </article>
  );
}

/** Who wrote it, or X's own mark when we don't know. */
export function PostAvatar({ url }: { url?: string }) {
  return url ? (
    <Image
      src={url}
      alt=""
      width={36}
      height={36}
      unoptimized
      className="size-9 shrink-0 rounded-full bg-muted"
    />
  ) : (
    <span className="grid size-9 shrink-0 place-items-center rounded-full bg-black text-white dark:bg-white dark:text-black">
      <XMark className="size-4" />
    </span>
  );
}

function WriteReply({
  workspaceKey,
  post,
}: {
  workspaceKey: string;
  post: XPost;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const add = useChange(workspaceKey, (text: string) =>
    call("POST", `/workspaces/${workspaceKey}/x/drafts`, {
      text,
      post: post.id,
      is_reply: true,
    }),
  );
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        setError(null);
      }}
    >
      <DialogTrigger className="btn btn-quiet h-8! px-2.5! text-[13px]!">
        <Reply aria-hidden="true" />
        Reply
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Write a reply</DialogTitle>
        <DialogDescription className="line-clamp-3">
          {post.text}
        </DialogDescription>
        <form
          className="mt-2 flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            const fields = new FormData(event.currentTarget);
            add.mutate(String(fields.get("text")), {
              onSuccess: () => {
                setOpen(false);
                toast.success("Saved in your drafts");
              },
              onError: (problem) => setError(problem.message),
            });
          }}
        >
          <TextArea
            label="Your reply"
            name="text"
            rows={5}
            maxLength={4000}
            autoFocus
            required
          />
          <FormError>{error}</FormError>
          <SubmitButton busy={add.isPending}>Save draft</SubmitButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
