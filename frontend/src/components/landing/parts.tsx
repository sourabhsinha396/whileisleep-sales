"use client";

import type { LucideIcon } from "lucide-react";
import {
  type CSSProperties,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";

import "./landing.css";

import { cn } from "@/lib/utils";

/*
  What the drawings on the homepage are made of. They look like the product, and everything a visitor has no need to read
  is a bar in place of its text, so the one thing that changes is what they look at.
*/

/** Whether it's on screen, and whether they asked for less motion. */
export function useOnScreen() {
  const ref = useRef<HTMLDivElement>(null);
  const [onScreen, setOnScreen] = useState(false);
  const [still, setStill] = useState(false);
  useEffect(() => {
    if (!ref.current) return;
    setStill(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    const observer = new IntersectionObserver(
      ([entry]) => setOnScreen(entry.isIntersecting),
      { threshold: 0.3 },
    );
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return { ref, onScreen, still };
}

export function Bar({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "block h-1.5 rounded-full bg-muted-foreground/20",
        className,
      )}
    />
  );
}

export function Bars({ widths }: { widths: string[] }) {
  return (
    <span className="flex flex-col gap-2.5">
      {widths.map((width, i) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: a fixed drawing
        <Bar key={i} className={width} />
      ))}
    </span>
  );
}

const TONES = {
  good: "bg-success-soft text-success",
  bad: "bg-destructive/10 text-destructive",
  wait: "bg-warning-soft text-warning",
  blue: "bg-primary-soft text-primary",
  quiet: "bg-muted text-muted-foreground",
};

export function Tag({
  icon: Icon,
  tone,
  className,
  style,
  children,
}: {
  icon?: LucideIcon;
  tone: keyof typeof TONES;
  className?: string;
  style?: CSSProperties;
  children: ReactNode;
}) {
  return (
    <span
      style={style}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium whitespace-nowrap",
        TONES[tone],
        className,
      )}
    >
      {Icon ? <Icon className="size-3.5" /> : null}
      {children}
    </span>
  );
}

/** Lands `after` milliseconds from now. */
export const landing = (after: number): CSSProperties => ({
  animationDelay: `${after}ms`,
});
