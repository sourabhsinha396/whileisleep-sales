"use client";

import { Check, SquareTerminal } from "lucide-react";
import { useEffect, useState } from "react";

import { LogoMark } from "@/components/shell/LogoMark";
import { cn } from "@/lib/utils";
import { useOnScreen } from "./parts";

const LAST = 4;

/** One message, a yes in the browser, and the agent is at work. */
export function ConnectDemo() {
  const { ref, onScreen, still } = useOnScreen();
  const [now, setNow] = useState(0);
  const step = still ? LAST : now;
  useEffect(() => {
    if (!onScreen || still) return;
    const timer = setTimeout(
      () => setNow((step) => (step + 1) % (LAST + 1)),
      now === LAST ? 5000 : 1300,
    );
    return () => clearTimeout(timer);
  }, [onScreen, still, now]);
  const shown = (from: number) =>
    cn(
      "transition-all duration-500",
      step >= from ? "opacity-100" : "translate-y-1.5 opacity-0",
    );
  return (
    <div ref={ref} aria-hidden="true" className="relative pb-16 sm:pr-10">
      <div className="overflow-hidden rounded-2xl bg-[#10141d] text-[#e6eaf2] shadow-xl shadow-black/10 ring-1 ring-white/10">
        <p className="flex h-11 items-center gap-2 border-b border-white/10 px-4 text-xs text-[#98a3b8]">
          <SquareTerminal className="size-4" />
          Your agent
        </p>
        <div className="flex h-64 flex-col gap-4 p-5 font-mono text-[13px] leading-relaxed">
          <p className="rounded-xl bg-white/[0.07] px-3.5 py-3">
            <span className="mr-2 text-[#8fb2f2]">&gt;</span>
            Help me find customers. Read sales/llms.txt
          </p>
          {["Read the guide", "Signed in", "Read what you sell"].map(
            (line, i) => (
              <p
                key={line}
                className={cn("flex items-center gap-2.5", shown([1, 3, 4][i]))}
              >
                <Check className="size-4 text-[#6fd6a0]" />
                {line}
              </p>
            ),
          )}
        </div>
      </div>
      <div
        className={cn(
          "shadow-card absolute right-0 bottom-0 flex w-64 items-center gap-3 rounded-2xl bg-card p-4 shadow-xl",
          shown(2),
        )}
      >
        <LogoMark className="size-9" />
        <span className="flex-1 text-sm font-semibold">Let it in?</span>
        <span
          className={cn(
            "grid h-9 w-20 place-items-center rounded-full text-xs font-semibold transition-colors duration-300",
            step >= 3
              ? "bg-success-soft text-success"
              : "bg-[var(--brand-strong)] text-white",
          )}
        >
          {step >= 3 ? <Check className="size-4" /> : "Allow"}
        </span>
      </div>
    </div>
  );
}
