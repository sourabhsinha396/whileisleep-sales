"use client";

import { ArrowLeft, Loader2 } from "lucide-react";
import { type CSSProperties, type ReactNode, useEffect, useState } from "react";

import { ItemDetail } from "@/components/outreach/ItemDetail";
import { titleOf } from "@/components/outreach/text";
import { Avatar } from "@/components/shell/Avatar";
import { type Column, ResizeHandle, useWidth } from "@/components/shell/Resize";
import type { Item } from "@/lib/api";
import { cn } from "@/lib/utils";

const LIST: Column = {
  name: "people",
  label: "Width of the list",
  start: 288,
  min: 220,
  max: 480,
};

/** A list with one of its items open beside it, or over it where there is no room. */
export function Queue({
  workspaceKey,
  items,
  footer,
  hasAddress,
  empty,
  openId,
}: {
  /** Who to open first, when they came here for one person. */
  openId?: number;
  workspaceKey: string;
  items: Item[];
  footer: string;
  hasAddress: boolean;
  empty: ReactNode;
}) {
  const width = useWidth(LIST);
  const [picked, setPicked] = useState<number | null>(openId ?? null);
  // Where the last one was, so finishing it opens the one that takes its place.
  const [place, setPlace] = useState(0);
  const index = items.findIndex((item) => item.id === picked);
  const at = index >= 0 ? index : Math.min(place, items.length - 1);
  const open = items[at];

  const go = (next: number) => {
    const item = items[next];
    if (!item) return;
    setPicked(item.id);
    setPlace(next);
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (target.closest("input, textarea, select, [role=menu], [role=dialog]"))
        return;
      if (event.key === "j") go(at + 1);
      else if (event.key === "k") go(at - 1);
      else return;
      event.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (!open) return <>{empty}</>;
  // On a small screen the list shows until one is picked.
  const reading = index >= 0;
  return (
    <div className="@container flex-1">
      <div className="flex min-h-full items-stretch">
        <ul
          aria-label="People"
          style={{ "--list": `${width}px` } as CSSProperties}
          className={cn(
            "w-full shrink-0 space-y-0.5 p-3 @3xl:sticky @3xl:top-0 @3xl:block @3xl:max-h-[calc(100dvh-1rem-var(--bar,0px))] @3xl:w-(--list) @3xl:max-w-1/2 @3xl:self-start @3xl:overflow-y-auto",
            reading && "hidden",
          )}
        >
          {items.map((item, i) => (
            <li key={item.id}>
              <Row item={item} open={i === at} onClick={() => go(i)} />
            </li>
          ))}
        </ul>
        <ResizeHandle column={LIST} className="hidden @3xl:block" />
        <div
          className={cn(
            "min-w-0 flex-1 p-4 @3xl:block @3xl:border-l @3xl:p-6",
            !reading && "hidden",
          )}
        >
          <button
            type="button"
            onClick={() => setPicked(null)}
            className="mb-4 flex items-center gap-2 text-sm text-muted-foreground @3xl:hidden"
          >
            <ArrowLeft className="size-4" aria-hidden="true" />
            All people
          </button>
          <ItemDetail
            key={open.id}
            workspaceKey={workspaceKey}
            item={open}
            footer={footer}
            hasAddress={hasAddress}
            onDone={() => {
              setPlace(at);
            }}
          />
        </div>
      </div>
    </div>
  );
}

function Row({
  item,
  open,
  onClick,
}: {
  item: Item;
  open: boolean;
  onClick: () => void;
}) {
  const note =
    item.status === "finding"
      ? "Looking for an address"
      : (item.status === "lead" || item.status === "no_email") &&
          (item.linkedin_at || item.linkedin_messaged_at)
        ? item.linkedin_messaged_at
          ? "Sent a message on LinkedIn"
          : "Asked to connect on LinkedIn"
        : item.status === "lead"
          ? [item.role, item.company].filter(Boolean).join(", ")
          : item.status === "no_email"
            ? "No address found"
            : item.status === "replied"
              ? "Replied"
              : item.follow_up_due
                ? "Follow up, no answer yet"
                : item.subject || item.about || item.domain;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={open ? "true" : undefined}
      className={cn(
        "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors",
        open ? "@3xl:shadow-card @3xl:bg-card" : "hover:bg-foreground/[0.035]",
      )}
    >
      <Avatar name={titleOf(item)} size={34} />
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className="truncate text-sm font-semibold">
            {titleOf(item)}
          </span>
          {item.is_sample ? (
            <span className="ml-auto shrink-0 text-[11px] text-muted-foreground">
              Sample
            </span>
          ) : null}
        </span>
        <span className="block truncate text-[13px] text-muted-foreground">
          {note}
        </span>
      </span>
      {item.status === "finding" ? (
        <Loader2
          className="size-4 shrink-0 animate-spin text-muted-foreground"
          aria-hidden="true"
        />
      ) : null}
    </button>
  );
}
