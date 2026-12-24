"use client";

import { ArrowDownWideNarrow, Check, ChevronDown } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Video, YouTube } from "@/lib/api";
import { cn } from "@/lib/utils";

const KINDS = [
  ["all", "All"],
  ["videos", "Videos"],
  ["shorts", "Shorts"],
] as const;
const AGES = [
  ["any", "Any time"],
  ["30", "Last 30 days"],
  ["90", "Last 3 months"],
  ["180", "Last 6 months"],
] as const;
const SORTS = [
  ["times", "Furthest above usual"],
  ["views", "Most views"],
  ["newest", "Newest"],
] as const;

export interface View {
  kind: (typeof KINDS)[number][0];
  age: (typeof AGES)[number][0];
  /** "all", or a topic or watched channel such as "topic-3". */
  source: string;
  sort: (typeof SORTS)[number][0];
}
export const START: View = {
  kind: "all",
  age: "any",
  source: "all",
  sort: "times",
};

const time = (video: Video) => new Date(video.published_at).getTime();
const ORDER = {
  times: (a: Video, b: Video) => b.times_usual - a.times_usual,
  views: (a: Video, b: Video) => b.views - a.views,
  newest: (a: Video, b: Video) => time(b) - time(a),
};

export function pick(videos: Video[], { kind, age, source, sort }: View) {
  const since = age === "any" ? 0 : Date.now() - Number(age) * 86_400_000;
  return videos
    .filter(
      (video) =>
        (kind === "all" || video.is_short === (kind === "shorts")) &&
        time(video) >= since &&
        (source === "all" ||
          source === `topic-${video.topic_id}` ||
          source === `channel-${video.channel_id}`),
    )
    .sort(ORDER[sort]);
}

const sourcesOf = (data: YouTube): [string, string][] => [
  ...data.topics.map((t): [string, string] => [`topic-${t.id}`, t.text]),
  ...data.channels.map((c): [string, string] => [`channel-${c.id}`, c.title]),
];

/** The topic or channel someone picked may have been removed since. */
export const withKnownSource = (view: View, data: YouTube): View =>
  sourcesOf(data).some(([value]) => value === view.source)
    ? view
    : { ...view, source: "all" };

export function Filters({
  data,
  view,
  onChange,
}: {
  data: YouTube;
  view: View;
  onChange: (view: View) => void;
}) {
  const sources = sourcesOf(data);
  return (
    <div className="flex flex-wrap items-center gap-2 px-4 pt-4 md:px-6 md:pt-5">
      <fieldset className="shadow-card flex rounded-full bg-card p-1">
        <legend className="sr-only">Length</legend>
        {KINDS.map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={view.kind === value}
            onClick={() => onChange({ ...view, kind: value })}
            className={cn(
              "h-8 rounded-full px-3.5 text-[13px] font-medium transition-colors",
              view.kind === value
                ? "bg-primary-soft text-primary"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {label}
          </button>
        ))}
      </fieldset>
      <Choice
        name="Published"
        options={AGES}
        value={view.age}
        onChange={(age) => onChange({ ...view, age })}
      />
      {sources.length > 1 ? (
        <Choice
          name="Found through"
          options={[["all", "All topics and channels"], ...sources]}
          value={view.source}
          onChange={(next) => onChange({ ...view, source: next })}
        />
      ) : null}
      <span className="sm:ml-auto">
        <Choice
          name="Sort by"
          icon={<ArrowDownWideNarrow aria-hidden="true" />}
          options={SORTS}
          value={view.sort}
          onChange={(sort) => onChange({ ...view, sort })}
        />
      </span>
    </div>
  );
}

function Choice<T extends string>({
  name,
  icon,
  options,
  value,
  onChange,
}: {
  name: string;
  icon?: React.ReactNode;
  options: readonly (readonly [T, string])[];
  value: T;
  onChange: (value: T) => void;
}) {
  const label = options.find(([option]) => option === value)?.[1];
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={`${name}: ${label}`}
        className="btn btn-plain max-w-64 rounded-full text-[13px]!"
      >
        {icon}
        <span className="truncate">{label}</span>
        <ChevronDown aria-hidden="true" />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-48 rounded-xl">
        {options.map(([option, text]) => (
          <DropdownMenuItem key={option} onClick={() => onChange(option)}>
            <span className="flex-1">{text}</span>
            {option === value ? (
              <Check className="size-4 text-primary" aria-hidden="true" />
            ) : null}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
