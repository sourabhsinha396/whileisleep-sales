"use client";

import { ArrowLeft, type LucideIcon } from "lucide-react";
import Link from "next/link";
import type { CSSProperties } from "react";

import { type Column, ResizeHandle, useWidth } from "@/components/shell/Resize";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

const MENU: Column = {
  name: "second-menu",
  label: "Width of this menu",
  start: 224,
  min: 176,
  max: 320,
};

export interface SideTab<T extends string> {
  value: T;
  label: string;
  icon: LucideIcon;
  count?: number;
  /** Used less often, so it stands at the bottom. These come last. */
  low?: boolean;
}

/**
 * A page whose parts are listed in a second menu beside the main one,
 * and above the page where there is no room beside it.
 */
export function SideTabs<T extends string>({
  title,
  back,
  tabs,
  value,
  onValueChange,
  children,
}: {
  title?: string;
  /** The list this page was opened from. */
  back?: { href: string; label: string };
  tabs: SideTab<T>[];
  value: T;
  onValueChange: (value: T) => void;
  /** The page's header and a TabsContent for each tab. */
  children: React.ReactNode;
}) {
  const width = useWidth(MENU);
  return (
    <Tabs
      orientation="vertical"
      value={value}
      onValueChange={(next) => onValueChange(next as T)}
      className="flex-1 gap-0 max-lg:flex-col"
    >
      {/* As tall as the sheet it stands in, which leaves 0.5rem above and below. */}
      <div
        style={{ "--menu": `${width}px` } as CSSProperties}
        className="flex shrink-0 flex-col gap-2 px-3 pt-4 max-lg:border-b max-lg:border-border max-lg:pb-2 lg:sticky lg:top-0 lg:h-[calc(100dvh-1rem-var(--bar,0px))] lg:w-(--menu) lg:gap-4 lg:overflow-y-auto lg:pt-5 lg:pb-4"
      >
        {back ? (
          <Link
            href={back.href}
            className="flex min-w-0 items-center gap-2 px-3 text-[13px] text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="size-3.5 shrink-0" aria-hidden="true" />
            <span className="truncate">{back.label}</span>
          </Link>
        ) : null}
        {title ? (
          <p className="px-3 text-[19px] leading-tight font-bold tracking-tight">
            {title}
          </p>
        ) : null}
        <TabsList
          variant="line"
          className="w-full justify-start gap-0.5 overflow-x-auto lg:flex-1 p-px [scrollbar-width:none] max-lg:flex-row!"
        >
          {tabs.map((tab, i) => (
            <TabsTrigger
              key={tab.value}
              value={tab.value}
              className={cn(
                "group/side h-9 flex-none gap-2.5 rounded-[10px] border-0 px-3 text-sm font-normal text-muted-foreground after:hidden hover:bg-foreground/5 max-lg:w-auto! data-active:bg-card! data-active:font-semibold data-active:text-foreground data-active:shadow-(--elev-card)!",
                tab.low && !tabs[i - 1]?.low && "lg:mt-auto",
              )}
            >
              <tab.icon
                className="group-data-active/side:text-primary"
                aria-hidden="true"
              />
              <span className="truncate">{tab.label}</span>
              {tab.count === undefined ? null : (
                <span className="ml-auto text-xs font-normal text-muted-foreground tabular-nums">
                  {tab.count}
                </span>
              )}
            </TabsTrigger>
          ))}
        </TabsList>
      </div>
      <ResizeHandle column={MENU} className="hidden lg:block" />
      <div className="@container flex min-w-0 flex-1 flex-col lg:border-l lg:border-border">
        {children}
      </div>
    </Tabs>
  );
}
