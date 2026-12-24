"use client";

import { Lightbulb } from "lucide-react";
import Image from "next/image";
import { useState } from "react";

import {
  Field,
  FormError,
  SubmitButton,
  TextArea,
} from "@/components/shell/fields";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { call, type Video } from "@/lib/api";
import { useChange } from "@/lib/query";

const short = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumFractionDigits: 1,
});
const month = new Intl.DateTimeFormat("en", {
  month: "short",
  year: "numeric",
});
export const count = (n: number) => short.format(n);
/** 12.3 -> "12×", 3.4 -> "3.4×" */
export const times = (n: number) => `${n < 10 ? n.toFixed(1) : Math.round(n)}×`;

export function VideoCard({
  workspaceKey,
  video,
}: {
  workspaceKey: string;
  video: Video;
}) {
  return (
    <article className="flex h-full flex-col">
      <a href={video.url} target="_blank" rel="noreferrer" className="group">
        <span className="relative block aspect-video overflow-hidden rounded-xl bg-muted">
          {video.thumbnail_url ? (
            <Image
              src={video.thumbnail_url}
              alt=""
              fill
              unoptimized
              className="object-cover"
            />
          ) : null}
          <span className="absolute top-2 left-2 rounded-full bg-success px-2.5 py-1 text-xs font-bold text-white tabular-nums">
            {times(video.times_usual)}
          </span>
          {video.is_short ? (
            <span className="absolute right-2 bottom-2 rounded-md bg-black/75 px-1.5 py-0.5 text-[11px] font-medium text-white">
              Short
            </span>
          ) : null}
        </span>
        <span className="mt-2.5 line-clamp-2 text-sm leading-snug font-semibold group-hover:text-primary">
          {video.title}
        </span>
      </a>
      <p className="mt-1 text-[13px] text-muted-foreground">
        {video.channel} · {month.format(new Date(video.published_at))}
      </p>
      {video.why ? (
        <p className="mt-1.5 text-[13px] leading-relaxed">{video.why}</p>
      ) : null}
      <div className="mt-auto flex items-center justify-between gap-2 pt-1">
        <p className="text-[13px] text-muted-foreground">
          {count(video.views)} views, usually {count(video.usual_views)}
        </p>
        <NewIdea workspaceKey={workspaceKey} video={video} />
      </div>
    </article>
  );
}

function NewIdea({
  workspaceKey,
  video,
}: {
  workspaceKey: string;
  video: Video;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const add = useChange(workspaceKey, (fields: object) =>
    call("POST", `/workspaces/${workspaceKey}/youtube/ideas`, {
      ...fields,
      videos: [video.id],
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
        <Lightbulb aria-hidden="true" />
        Use it
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Save an idea</DialogTitle>
        <DialogDescription>
          From "{video.title}". Take what made it work, not the video itself.
        </DialogDescription>
        <form
          className="mt-2 flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            add.mutate(Object.fromEntries(new FormData(event.currentTarget)), {
              onSuccess: () => setOpen(false),
              onError: (problem) => setError(problem.message),
            });
          }}
        >
          <Field
            label="Title of your video"
            name="title"
            maxLength={100}
            autoFocus
            required
          />
          <TextArea
            label="The first 10 seconds"
            name="hook"
            maxLength={500}
            placeholder="What you say or show first"
          />
          <FormError>{error}</FormError>
          <SubmitButton busy={add.isPending}>Save idea</SubmitButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
