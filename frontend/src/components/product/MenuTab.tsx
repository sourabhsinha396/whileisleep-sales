"use client";

import { Clapperboard, MessagesSquare, SquarePlay } from "lucide-react";

import { XMark } from "@/components/x/XMark";
import type { HiddenPage, Workspace } from "@/lib/api";
import { useSaveWorkspace } from "@/lib/query";
import { cn } from "@/lib/utils";

/** What can be taken out of the menu. Today and Outreach always stay. */
export const PAGES = [
  { page: "youtube", label: "YouTube", icon: SquarePlay },
  { page: "reddit", label: "Reddit", icon: MessagesSquare },
  { page: "x", label: "X", icon: XMark },
  { page: "shorts", label: "3D Shorts", icon: Clapperboard },
] as const;

export function MenuTab({ workspace }: { workspace: Workspace }) {
  const save = useSaveWorkspace(workspace.key);
  const hidden = workspace.hidden_pages;
  const toggle = (page: HiddenPage) =>
    save.mutate({
      hidden_pages: hidden.includes(page)
        ? hidden.filter((other) => other !== page)
        : [...hidden, page],
    });
  return (
    <section className="shadow-card rounded-2xl bg-card">
      <ul className="divide-y">
        {PAGES.map(({ page, label, icon: Icon }) => {
          const shown = !hidden.includes(page);
          return (
            <li key={page} className="flex items-center gap-3 px-5 py-3.5">
              <Icon
                className="size-[18px] shrink-0 text-muted-foreground"
                aria-hidden="true"
              />
              <span className="flex-1 text-sm font-medium">{label}</span>
              <button
                type="button"
                role="switch"
                aria-checked={shown}
                aria-label={`Show ${label}`}
                disabled={save.isPending}
                onClick={() => toggle(page)}
                className={cn(
                  "relative h-6 w-11 shrink-0 rounded-full transition-colors focus-visible:ring-3 focus-visible:ring-primary/30 focus-visible:outline-none",
                  shown ? "bg-primary" : "bg-foreground/20",
                )}
              >
                <span
                  className={cn(
                    "absolute top-0.5 left-0.5 size-5 rounded-full bg-white shadow transition-transform",
                    shown && "translate-x-5",
                  )}
                />
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
