import {
  ArrowBigUp,
  Ban,
  Bot,
  Building2,
  CalendarClock,
  Check,
  History,
  Lightbulb,
  Mail,
  Play,
  Send,
} from "lucide-react";

import { Avatar } from "@/components/shell/Avatar";
import { cn } from "@/lib/utils";
import { Bar, Bars, landing, Tag } from "./parts";

/* Five things the product does, each before and after. People and companies are made up. */

type Scene = { done: boolean };

const LEADS = [
  {
    name: "Aisha Rahman",
    role: "Head of support, Northdesk",
    why: "Hiring for support",
  },
  { name: "Tom Becker", role: "Founder, Paperlane", why: "Just launched" },
  {
    name: "Mei Tanaka",
    role: "Support lead, Coppermill",
    why: "Slow to reply",
  },
];

/** They ask for leads, and get people with a reason to write and an email address. */
export function LeadsScene({ done }: Scene) {
  return (
    <div className="grid h-full grid-rows-[auto_1fr] sm:grid-cols-[4fr_7fr] sm:grid-rows-1">
      <div className="flex flex-col justify-center gap-3 border-b p-4 text-[13px] sm:border-r sm:border-b-0 sm:p-6 sm:text-sm">
        <p className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-md bg-[var(--brand-strong)] px-3.5 py-2.5 text-white">
          Find people who need our support tool
        </p>
        <div className="flex items-end gap-2">
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary-soft text-primary">
            <Bot className="size-4" />
          </span>
          <p
            key={String(done)}
            className="land-in rounded-2xl rounded-bl-md bg-muted px-3.5 py-2.5 font-medium"
          >
            {done ? "Here are 3 leads." : "Looking..."}
          </p>
        </div>
      </div>
      <ul className="flex min-w-0 flex-col justify-center gap-2 bg-[var(--sheet)] p-3 sm:gap-3 sm:p-7">
        {LEADS.map(({ name, role, why }, i) =>
          done ? (
            <li
              key={name}
              className="land-in shadow-card flex h-[4.75rem] items-center gap-3 rounded-2xl bg-card px-3 sm:h-[5.5rem] sm:gap-4 sm:px-5"
              style={landing(300 + i * 350)}
            >
              <Avatar name={name} size={40} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold sm:text-[15px]">
                  {name}
                </span>
                <span className="block truncate text-xs text-muted-foreground sm:text-[13px]">
                  {role}
                </span>
                <span className="mt-0.5 block truncate text-xs font-medium text-primary">
                  {why}
                </span>
              </span>
              <Tag icon={Mail} tone="good">
                Email
                <span className="-ml-0.5 max-sm:hidden">found</span>
              </Tag>
            </li>
          ) : (
            <li
              key={name}
              className="flex h-[4.75rem] items-center gap-3 rounded-2xl border-2 border-dashed px-3 sm:h-[5.5rem] sm:gap-4 sm:px-5"
            >
              <span className="size-10 rounded-full bg-muted-foreground/15" />
              <span className="flex-1">
                <Bars widths={["w-1/3", "w-1/2"]} />
              </span>
            </li>
          ),
        )}
      </ul>
    </div>
  );
}

const COMPANIES = [
  { name: "Northdesk", ok: true },
  {
    name: "Tidewater",
    ok: false,
    tone: "wait",
    icon: History,
    says: "Wrote in May",
  },
  { name: "Paperlane", ok: true },
  { name: "Greyhill", ok: false, tone: "bad", icon: Ban, says: "Said no" },
  { name: "Coppermill", ok: true },
] as const;

/** What a new chat has forgotten. */
export function CheckScene({ done }: Scene) {
  return (
    <div className="grid h-full grid-rows-[1fr_auto] sm:grid-cols-[7fr_4fr] sm:grid-rows-1">
      <ul className="flex flex-col justify-center gap-2 bg-[var(--sheet)] p-4 sm:gap-2.5 sm:p-8">
        {COMPANIES.map((row, i) => (
          <li
            key={row.name}
            className="shadow-card flex h-11 items-center gap-3 rounded-xl bg-card px-3.5 text-sm sm:h-12"
          >
            <Building2 className="size-4 shrink-0 text-muted-foreground" />
            <span
              className={cn(
                "font-medium transition-colors duration-500",
                done && !row.ok && "text-muted-foreground line-through",
              )}
            >
              {row.name}
            </span>
            <Bar className="w-1/5 max-sm:hidden" />
            <span className="ml-auto">
              {done ? (
                row.ok ? (
                  <Tag
                    icon={Check}
                    tone="good"
                    className="land-in"
                    style={landing(i * 160)}
                  >
                    New
                  </Tag>
                ) : (
                  <Tag
                    icon={row.icon}
                    tone={row.tone}
                    className="land-in"
                    style={landing(i * 160)}
                  >
                    {row.says}
                  </Tag>
                )
              ) : (
                <Bar className="w-14" />
              )}
            </span>
          </li>
        ))}
      </ul>
      <div className="flex items-center justify-center gap-4 border-t p-4 sm:flex-col sm:gap-1 sm:border-t-0 sm:border-l">
        <span
          key={String(done)}
          className={cn(
            "land-in text-5xl font-medium tracking-tight tabular-nums sm:text-7xl",
            !done && "text-muted-foreground/40",
          )}
          style={landing(done ? 800 : 0)}
        >
          {done ? 3 : "?"}
        </span>
        <span className="text-sm text-muted-foreground">to write to today</span>
      </div>
    </div>
  );
}

const QUEUE = ["Lin Zhao", "Marek Novak", "Aisha Rahman"];

export function EmailScene({ done }: Scene) {
  return (
    <div className="grid h-full sm:grid-cols-[4fr_8fr]">
      <ul className="hidden flex-col gap-1 border-r p-3 sm:flex">
        {QUEUE.map((name, i) => {
          const open = i === 2;
          return (
            <li
              key={name}
              className={cn(
                "flex items-center gap-3 rounded-xl px-3 py-3 text-sm",
                open && "bg-primary-soft",
              )}
            >
              <Avatar name={name} size={34} />
              <span className="flex min-w-0 flex-1 flex-col gap-1.5">
                <span className="truncate font-medium">{name}</span>
                <Bar className="w-3/5" />
              </span>
              {!open || done ? (
                <Check
                  className="land-in size-4 shrink-0 text-success"
                  style={landing(open ? 500 : 0)}
                />
              ) : null}
            </li>
          );
        })}
      </ul>
      <div className="flex min-w-0 items-center bg-[var(--sheet)] p-4 sm:p-8">
        <div className="relative w-full max-sm:pb-20">
          <div
            className={cn(
              "shadow-card rounded-2xl bg-card p-5 transition-all duration-700 sm:p-6",
              done && "-translate-y-2 opacity-60",
            )}
          >
            <div className="flex items-center gap-3">
              <Avatar name="Aisha Rahman" size={36} />
              <span className="text-sm font-semibold">Aisha Rahman</span>
              <Tag tone="blue" className="ml-auto max-sm:hidden">
                Hiring for support
              </Tag>
            </div>
            <p className="mt-4 border-t pt-4 font-semibold">
              Your two support roles
            </p>
            <div className="mt-4">
              <Bars widths={["w-1/4", "w-full", "w-11/12", "w-3/5"]} />
            </div>
            <p className="mt-4 text-[15px]">Which question do you get most?</p>
          </div>
          {done ? (
            <div className="absolute inset-x-0 bottom-0 flex sm:-bottom-3 flex-wrap justify-center gap-2">
              <Tag
                icon={Send}
                tone="good"
                className="land-in shadow-card px-3.5! py-2! text-sm!"
                style={landing(300)}
              >
                Sent from your address
              </Tag>
              <Tag
                icon={CalendarClock}
                tone="blue"
                className="land-in shadow-card px-3.5! py-2! text-sm!"
                style={landing(700)}
              >
                Follow up in 4 days
              </Tag>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function AnswerScene({ done }: Scene) {
  return (
    <div className="flex h-full items-center justify-center bg-[var(--sheet)] p-4 sm:p-8">
      <div className="w-full max-w-xl">
        <div className="shadow-card flex gap-4 rounded-2xl bg-card p-4 sm:p-5">
          <span className="flex flex-col items-center gap-0.5 text-xs font-semibold text-muted-foreground tabular-nums">
            <ArrowBigUp className="size-5" />
            48
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-xs text-muted-foreground">r/smallbusiness</p>
            <p className="mt-1 mb-3.5 font-semibold">
              How do you answer support alone?
            </p>
            <Bars widths={["w-full", "w-4/5"]} />
          </div>
        </div>
        <div className="flex">
          <span className="mb-10 ml-7 w-7 shrink-0 rounded-bl-2xl border-b-2 border-l-2" />
          <div className="min-w-0 flex-1 pt-4">
            <div
              key={String(done)}
              className={cn(
                "land-in flex min-h-28 flex-col justify-center rounded-2xl p-4 sm:p-5",
                done ? "bg-card ring-2 ring-primary" : "border-2 border-dashed",
              )}
            >
              {done ? (
                <>
                  <p className="mb-3.5 text-[15px] font-medium">
                    Start with the five questions you get most.
                  </p>
                  <Bars widths={["w-11/12", "w-2/3"]} />
                </>
              ) : (
                <p className="text-center text-sm text-muted-foreground">
                  Your answer
                </p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

const VIEWS = [22, 17, 26, 20, 15, 24, 100, 19, 23];
const HIT = 6;

/** One video that did far better than its channel usually does. */
export function LearnScene({ done }: Scene) {
  return (
    <div className="grid h-full grid-rows-[1fr_auto] sm:grid-cols-[7fr_5fr] sm:grid-rows-1">
      <div className="flex flex-col justify-end bg-[var(--sheet)] px-5 pt-10 sm:px-10 sm:pt-14">
        <div className="flex min-h-0 flex-1 items-end gap-1.5 sm:gap-2.5">
          {VIEWS.map((views, i) => {
            const hit = i === HIT;
            return (
              <span
                // biome-ignore lint/suspicious/noArrayIndexKey: a fixed drawing
                key={i}
                className={cn(
                  "relative flex-1 rounded-t-md transition-[height,background-color] duration-700",
                  hit && done ? "bg-[var(--brand)]" : "bg-muted-foreground/20",
                )}
                style={{ height: `${hit && !done ? 20 : views * 0.9}%` }}
              >
                {hit && done ? (
                  <Tag
                    tone="blue"
                    className="land-in absolute -top-9 left-1/2 -ml-7 font-semibold!"
                    style={landing(600)}
                  >
                    5x usual
                  </Tag>
                ) : null}
              </span>
            );
          })}
        </div>
        <p className="border-t py-3 text-xs text-muted-foreground">
          Views of each video
        </p>
      </div>
      <div className="flex items-center gap-4 border-t p-4 sm:flex-col sm:items-stretch sm:justify-center sm:gap-5 sm:border-t-0 sm:border-l sm:p-8">
        <span className="relative grid aspect-video w-2/5 place-items-center rounded-xl bg-[var(--brand-strong)] sm:w-full">
          <span className="grid size-10 place-items-center rounded-full bg-white/20">
            <Play className="size-4 fill-white text-white" />
          </span>
          <span className="absolute right-2 bottom-2 left-2 h-1 rounded-full bg-white/25">
            <span
              className={cn(
                "block h-full rounded-full bg-white transition-[width] duration-[2500ms]",
                done ? "w-4/5" : "w-1/12",
              )}
            />
          </span>
        </span>
        <div className="min-h-14 min-w-0 flex-1 sm:flex-none">
          {done ? (
            <p
              className="land-in flex items-center gap-2.5 text-sm font-semibold"
              style={landing(900)}
            >
              <span className="grid size-9 shrink-0 place-items-center rounded-full bg-warning-soft text-warning">
                <Lightbulb className="size-4" />
              </span>
              An idea for your own
            </p>
          ) : (
            <Bars widths={["w-4/5", "w-1/2"]} />
          )}
        </div>
      </div>
    </div>
  );
}
