"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { useSteps } from "@/lib/query";
import { progress, TEXTS } from "./steps";

/** In the menu until every step that counts is done. */
export function StartRow({ workspaceKey }: { workspaceKey: string }) {
  const steps = useSteps(workspaceKey);
  const href = `/w/${workspaceKey}/start`;
  const here = usePathname() === href;
  if (!steps.data) return null;
  const { essential, done, next } = progress(steps.data);
  if (!next) return null;
  return (
    <Link
      href={href}
      aria-current={here ? "page" : undefined}
      className="shadow-card group block rounded-xl bg-card p-3 text-[13px]"
    >
      <span className="flex items-center justify-between gap-2">
        <span className="font-semibold">Get started</span>
        <span className="text-muted-foreground tabular-nums">
          {done} of {essential.length}
        </span>
      </span>
      <span className="mt-0.5 flex items-center gap-2 text-muted-foreground">
        <span className="min-w-0 flex-1 truncate">{TEXTS[next.key].title}</span>
        <ArrowRight
          className="size-4 shrink-0 text-primary transition-transform group-hover:translate-x-0.5"
          aria-hidden="true"
        />
      </span>
      <span
        aria-hidden="true"
        className="mt-2 block h-1 overflow-hidden rounded-full bg-primary-soft"
      >
        <span
          className="block h-full rounded-full bg-primary transition-[width] duration-500"
          style={{ width: `${(done / essential.length) * 100}%` }}
        />
      </span>
    </Link>
  );
}
