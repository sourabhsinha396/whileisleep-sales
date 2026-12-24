"use client";

import { Check, ChevronDown, Clapperboard, ExternalLink } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Field } from "@/components/shell/fields";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { times } from "@/components/youtube/VideoCard";
import { call, type Idea, type IdeaStatus } from "@/lib/api";
import { useChange } from "@/lib/query";

const DONE: Record<IdeaStatus, string> = {
  waiting: "Back in your ideas",
  making: "Marked as making",
  made: "Marked as made",
  skipped: "Skipped",
};

interface Move {
  status: IdeaStatus;
  reason?: string;
  link?: string;
}

export function IdeaCard({
  workspaceKey,
  idea,
}: {
  workspaceKey: string;
  idea: Idea;
}) {
  const [finishing, setFinishing] = useState(false);
  const { mutate, isPending } = useChange(workspaceKey, (move: Move) =>
    call("POST", `/workspaces/${workspaceKey}/youtube/ideas/${idea.id}`, move),
  );
  const { status, link } = idea;
  const move = (next: Move) =>
    mutate(next, {
      onSuccess: () => setFinishing(false),
    });
  const skip = (reason: string) => {
    mutate({ status: "skipped", reason });
    toast(DONE.skipped, {
      action: { label: "Undo", onClick: () => mutate({ status, link }) },
    });
  };
  return (
    <article className="shadow-card rounded-2xl bg-card p-5">
      <h2 className="text-[17px] leading-snug font-bold tracking-tight">
        {idea.title}
      </h2>
      {idea.why ? (
        <p className="mt-1 text-sm text-muted-foreground">{idea.why}</p>
      ) : null}
      {idea.hook ? (
        <p className="mt-4 rounded-xl bg-primary-soft px-4 py-3 text-sm leading-relaxed">
          <span className="font-semibold">First 10 seconds. </span>
          {idea.hook}
        </p>
      ) : null}
      {idea.outline ? (
        <p className="mt-4 text-sm leading-relaxed whitespace-pre-line">
          {idea.outline}
        </p>
      ) : null}
      {idea.videos.length ? (
        <ul className="mt-4 flex flex-col gap-1.5 text-[13px] text-muted-foreground">
          {idea.videos.map((video) => (
            <li key={video.id} className="flex items-baseline gap-2">
              {video.times_usual ? (
                <span className="font-semibold text-success tabular-nums">
                  {times(video.times_usual)}
                </span>
              ) : null}
              <a
                href={video.url}
                target="_blank"
                rel="noreferrer"
                className="min-w-0 truncate hover:text-foreground"
              >
                {video.title}
              </a>
            </li>
          ))}
        </ul>
      ) : null}
      {finishing ? (
        <form
          className="mt-5 flex flex-wrap items-end gap-2 border-t pt-4"
          onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            move({ status: "made", link: String(data.get("link")) });
          }}
        >
          <div className="min-w-56 flex-1">
            <Field
              label="Link to your video, if it's out"
              name="link"
              type="url"
              placeholder="https://youtu.be/..."
              maxLength={500}
              autoFocus
            />
          </div>
          <button
            type="submit"
            disabled={isPending}
            className="btn btn-primary h-11!"
          >
            Save
          </button>
        </form>
      ) : (
        <div className="mt-5 flex flex-wrap items-center gap-2">
          {status === "waiting" ? (
            <button
              type="button"
              disabled={isPending}
              onClick={() => move({ status: "making" })}
              className="btn btn-primary"
            >
              <Clapperboard aria-hidden="true" />
              I'll make it
            </button>
          ) : status === "making" ? (
            <button
              type="button"
              disabled={isPending}
              onClick={() => setFinishing(true)}
              className="btn btn-primary"
            >
              <Check aria-hidden="true" />I made it
            </button>
          ) : link ? (
            <a
              href={link}
              target="_blank"
              rel="noreferrer"
              className="btn btn-plain"
            >
              <ExternalLink aria-hidden="true" />
              Watch it
            </a>
          ) : null}
          {status === "making" ? (
            <span className="text-sm text-muted-foreground">
              You're making this
            </span>
          ) : null}
          {status === "made" ? null : (
            <DropdownMenu>
              <DropdownMenuTrigger
                disabled={isPending}
                className="btn btn-quiet ml-auto rounded-full"
              >
                Skip
                <ChevronDown aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent className="min-w-40 rounded-xl">
                <DropdownMenuItem onClick={() => skip("off_topic")}>
                  Not for my buyers
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => skip("bad_draft")}>
                  Weak idea
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>
      )}
    </article>
  );
}
