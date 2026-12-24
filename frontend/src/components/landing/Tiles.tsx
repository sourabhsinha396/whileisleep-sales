import {
  Ban,
  Check,
  Mail,
  MousePointer2,
  Repeat,
  SearchX,
  SkipForward,
} from "lucide-react";
import type { CSSProperties, ReactNode } from "react";

import { cn } from "@/lib/utils";
import { Tag } from "./parts";

/** What it promises. The drawing is the explanation, so each gets only a few words. */
export function Tiles() {
  return (
    <ul className="mt-14 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <Tile note="Nothing goes out without your yes" title="You press send">
        <Send />
      </Tile>
      <Tile note="A guess can't be saved" title="No made-up numbers">
        <Numbers />
      </Tile>
      <Tile note="It sees what you skip" title="It learns from you">
        <Learns />
      </Tile>
      <Tile note="They can't be written to again" title="No means no">
        <No />
      </Tile>
      <Tile note="No answer yet" title="It knows when to ask again">
        <FollowUp />
      </Tile>
      <Tile note="We found nobody" title="Then you don't pay">
        <Free />
      </Tile>
    </ul>
  );
}

function Tile({
  note,
  title,
  children,
}: {
  note: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <li className="shadow-card flex h-80 flex-col rounded-2xl bg-card p-6 sm:p-7">
      <div className="grid min-h-0 flex-1 place-items-center" aria-hidden>
        <div className="w-full max-w-72 text-sm">{children}</div>
      </div>
      <p className="mt-5 text-sm text-muted-foreground">{note}</p>
      <h3 className="mt-0.5 text-lg font-semibold tracking-tight">{title}</h3>
    </li>
  );
}

/** Arrives `at` seconds into the round. */
function Late({
  at,
  className,
  children,
}: {
  at: number;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <div
      className={cn("tile-late", className)}
      style={{ "--at": `${at}s` } as CSSProperties}
    >
      {children}
    </div>
  );
}

function Line({ className }: { className: string }) {
  return (
    <span
      className={cn("block h-2 rounded-full bg-muted-foreground/20", className)}
    />
  );
}

function Send() {
  return (
    <div className="shadow-card relative rounded-xl bg-[var(--sheet)] p-5">
      <div className="space-y-2.5">
        <Line className="w-2/5 bg-muted-foreground/40" />
        <Line className="w-full" />
        <Line className="w-4/5" />
      </div>
      <div className="relative mt-5 h-9 w-24">
        <span className="grid h-full place-items-center rounded-full bg-[var(--brand-strong)] font-semibold text-white">
          Send
        </span>
        <Late
          at={2}
          className="absolute inset-0 flex items-center justify-center gap-1.5 rounded-full bg-[var(--sheet)]"
        >
          <span className="flex size-full items-center justify-center gap-1.5 rounded-full bg-success-soft font-semibold text-success">
            <Check className="size-4" />
            Sent
          </span>
        </Late>
        <MousePointer2 className="tile-pointer absolute top-5 left-[4.5rem] size-6 fill-foreground text-card" />
      </div>
    </div>
  );
}

function Numbers() {
  return (
    <div className="flex flex-col items-start gap-3">
      <div className="shadow-card relative w-full rounded-xl bg-[var(--sheet)] px-4 py-3.5 text-base">
        We save teams{" "}
        <span className="relative font-semibold whitespace-nowrap">
          40%
          <Late
            at={1.2}
            className="absolute inset-x-[-3px] top-1/2 h-0.5 rounded-full bg-destructive"
          />
        </span>{" "}
        of their time.
      </div>
      <Late at={1.8}>
        <Tag icon={Ban} tone="bad">
          Not in your facts
        </Tag>
      </Late>
    </div>
  );
}

function Learns() {
  return (
    <div className="space-y-2">
      {["Agency", "Agency"].map((kind, i) => (
        <div
          // biome-ignore lint/suspicious/noArrayIndexKey: a fixed drawing
          key={i}
          className="flex h-11 items-center justify-between rounded-xl border border-dashed px-3.5 text-muted-foreground"
        >
          {kind}
          <Late at={0.6 + i * 0.6}>
            <Tag icon={SkipForward} tone="quiet">
              Skipped
            </Tag>
          </Late>
        </div>
      ))}
      <Late
        at={2.2}
        className="shadow-card flex h-11 items-center justify-between rounded-xl bg-[var(--sheet)] px-3.5 font-medium"
      >
        Software company
        <Tag icon={Check} tone="good">
          Next
        </Tag>
      </Late>
    </div>
  );
}

function No() {
  return (
    <div className="flex flex-col gap-3">
      <p className="w-fit rounded-2xl rounded-bl-md bg-muted px-4 py-3">
        Not for us, thanks.
      </p>
      <Late
        at={1.4}
        className="shadow-card flex h-12 items-center justify-between rounded-xl bg-[var(--sheet)] px-3.5"
      >
        <span className="text-muted-foreground line-through">Marek Novak</span>
        <Tag icon={Ban} tone="bad">
          Blocked
        </Tag>
      </Late>
    </div>
  );
}

/** Sent on Monday, and back in the list on Friday. */
function FollowUp() {
  return (
    <div className="shadow-card rounded-xl bg-[var(--sheet)] p-4">
      <div className="grid grid-cols-5 gap-1.5 text-center text-xs text-muted-foreground">
        {["M", "T", "W", "T", "F"].map((day, i) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: a fixed drawing
          <div key={i} className="flex flex-col gap-2">
            {day}
            <span
              className={cn(
                "relative grid h-14 place-items-center rounded-lg",
                i === 0 ? "bg-success-soft text-success" : "bg-muted",
              )}
            >
              {i === 0 ? <Check className="size-4" /> : null}
              {i > 0 ? (
                <Late
                  at={0.5 * i}
                  className={cn(
                    "absolute inset-0 grid place-items-center rounded-lg",
                    i === 4 && "bg-[var(--brand-strong)] text-white",
                  )}
                >
                  {i === 4 ? (
                    <Repeat className="size-4" />
                  ) : (
                    <span className="size-1.5 rounded-full bg-muted-foreground/40" />
                  )}
                </Late>
              ) : null}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

function Free() {
  return (
    <div className="space-y-2">
      {[
        { found: true, cost: "2 credits" },
        { found: false, cost: "0 credits" },
      ].map(({ found, cost }, i) => (
        <div
          key={cost}
          className={cn(
            "flex h-14 items-center gap-3 rounded-xl px-3.5",
            found ? "shadow-card bg-[var(--sheet)]" : "border border-dashed",
          )}
        >
          {found ? (
            <Mail className="size-4 text-primary" />
          ) : (
            <SearchX className="size-4 text-muted-foreground" />
          )}
          <Line className={found ? "w-2/5" : "w-1/4"} />
          <Late at={0.8 + i * 0.8} className="ml-auto">
            <Tag tone={found ? "quiet" : "good"}>{cost}</Tag>
          </Late>
        </div>
      ))}
    </div>
  );
}
