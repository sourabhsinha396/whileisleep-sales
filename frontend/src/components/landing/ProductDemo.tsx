"use client";

import {
  type LucideIcon,
  Mail,
  MessagesSquare,
  ShieldCheck,
  SquarePlay,
  UserRoundSearch,
} from "lucide-react";
import { type ComponentType, useEffect, useState } from "react";

import { cn } from "@/lib/utils";
import { LeadsScene } from "./LeadsScene";
import { useOnScreen } from "./parts";
import { AnswerScene, CheckScene, EmailScene, LearnScene } from "./scenes";

const DEMOS: {
  name: string;
  /** What it does for them, in one sentence. */
  says: string;
  icon: LucideIcon;
  /** One that changes when its button is pressed. Leads has none: it plays through by itself. */
  scene?: {
    Scene: ComponentType<{ done: boolean }>;
    /** The button in the picture, and how far they are before and after it's pressed. */
    press: string;
    unit: string;
    before: number;
    total: number;
  };
}[] = [
  {
    name: "Leads",
    says: "Ask your existing agent for leads.",
    icon: UserRoundSearch,
  },
  {
    name: "Check",
    says: "We know who you wrote to, and who said no.",
    icon: ShieldCheck,
    scene: {
      Scene: CheckScene,
      press: "Check them",
      unit: "checked",
      before: 0,
      total: 5,
    },
  },
  {
    name: "Email",
    says: "Your agent writes the email. You press send.",
    icon: Mail,
    scene: {
      Scene: EmailScene,
      press: "Send",
      unit: "sent",
      before: 2,
      total: 3,
    },
  },
  {
    name: "Reddit and X",
    says: "We find people asking, and draft your answer.",
    icon: MessagesSquare,
    scene: {
      Scene: AnswerScene,
      press: "Write an answer",
      unit: "answered",
      before: 1,
      total: 2,
    },
  },
  {
    name: "YouTube",
    says: "We find videos that took off, so you know what to make.",
    icon: SquarePlay,
    scene: {
      Scene: LearnScene,
      press: "Find what works",
      unit: "ideas",
      before: 3,
      total: 4,
    },
  },
];

const BEFORE = 2400;
const AFTER = 4200;
/** Leads: until the last one has landed, and then for reading them. */
const LEADS_BEFORE = 6000;
const LEADS_AFTER = 2800;

/** Plays through by itself, until they pick one. */
export function ProductDemo() {
  const { ref, onScreen, still } = useOnScreen();
  const [current, setCurrent] = useState(0);
  const [pressed, setPressed] = useState(false);
  const [held, setHeld] = useState(false);
  // Picking the one that's open plays it again.
  const [round, setRound] = useState(0);
  const done = pressed || still;
  const { name, says, scene } = DEMOS[current];
  const [before, after] = scene ? [BEFORE, AFTER] : [LEADS_BEFORE, LEADS_AFTER];
  const wait = pressed ? after : before;

  useEffect(() => {
    if (!onScreen || still || (pressed && held)) return;
    const timer = setTimeout(() => {
      if (pressed) setCurrent((i) => (i + 1) % DEMOS.length);
      setPressed(!pressed);
    }, wait);
    return () => clearTimeout(timer);
  }, [onScreen, still, pressed, held, wait]);

  return (
    <div ref={ref} className="text-left">
      {/* biome-ignore lint/a11y/useSemanticElements: a fieldset is for a form */}
      <div
        role="group"
        aria-label="What it does"
        className="mx-auto flex w-fit max-w-full gap-0.5 overflow-x-auto rounded-full bg-muted p-1 [scrollbar-width:none]"
      >
        {DEMOS.map((demo, i) => (
          <button
            key={demo.name}
            type="button"
            aria-pressed={i === current}
            onClick={() => {
              setHeld(true);
              setRound(round + 1);
              setCurrent(i);
              setPressed(false);
            }}
            className={cn(
              "flex shrink-0 items-center gap-2 rounded-full px-2 py-2 text-xs transition-colors min-[400px]:px-3 sm:px-4 sm:text-sm",
              i === current
                ? "shadow-card bg-card font-semibold"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            <demo.icon
              className={cn(
                "size-4 max-sm:hidden",
                i === current && "text-primary",
              )}
              aria-hidden="true"
            />
            {demo.name}
          </button>
        ))}
      </div>
      <p
        key={says}
        className="land-in mt-6 flex min-h-14 items-center justify-center text-center text-lg font-semibold tracking-tight text-balance sm:min-h-0 sm:text-xl"
      >
        {says}
      </p>
      <div className="shadow-card mt-4 rounded-[22px] bg-[var(--ground)] p-2 sm:p-3">
        <div
          key={`${name} ${round}`}
          aria-hidden="true"
          className="land-in shadow-card h-[30.5rem] overflow-hidden rounded-2xl bg-card sm:h-[28.5rem]"
        >
          {scene ? (
            <Pressed {...scene} done={done} />
          ) : (
            <LeadsScene playing={onScreen} />
          )}
        </div>
      </div>
    </div>
  );
}

/** A scene under a bar with its button, before and after it's pressed. */
function Pressed({
  Scene,
  press,
  unit,
  before,
  total,
  done,
}: NonNullable<(typeof DEMOS)[number]["scene"]> & { done: boolean }) {
  const count = done ? total : before;
  return (
    <>
      <div className="flex h-14 items-center justify-between gap-3 border-b px-4 sm:px-5">
        <p className="flex items-center gap-3 text-[13px] whitespace-nowrap text-muted-foreground tabular-nums">
          <span className="flex gap-1">
            {Array.from({ length: total }, (_, i) => (
              <span
                // biome-ignore lint/suspicious/noArrayIndexKey: a fixed drawing
                key={i}
                className={cn(
                  "h-1.5 w-4 rounded-full transition-colors duration-500 sm:w-7",
                  i < count ? "bg-success" : "bg-muted-foreground/20",
                )}
                style={{ transitionDelay: `${(i - before) * 120}ms` }}
              />
            ))}
          </span>
          {count} {unit}
        </p>
        {/* A picture of the button, so nothing here can be pressed. */}
        <span
          className={cn(
            "rounded-full bg-[var(--brand-strong)] px-4 py-2 text-xs font-semibold whitespace-nowrap text-white transition-all duration-300",
            done && "scale-95 opacity-40",
          )}
        >
          {press}
        </span>
      </div>
      <div className="h-[27rem] sm:h-[25rem]">
        <Scene done={done} />
      </div>
    </>
  );
}
