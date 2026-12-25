"use client";

import { type PointerEvent, useRef, useSyncExternalStore } from "react";

import { cn } from "@/lib/utils";

/** A column whose width they can change, in pixels. */
export interface Column {
  /** What its width is kept under in this browser. */
  name: string;
  label: string;
  start: number;
  min: number;
  max: number;
}

const STEP = 16;
const widths = new Map<string, number>();
const listeners = new Set<() => void>();

const keyOf = (column: Column) => `width:${column.name}`;
const within = (column: Column, width: number) =>
  Math.round(Math.min(column.max, Math.max(column.min, width)));

function read(column: Column) {
  const known = widths.get(column.name);
  if (known !== undefined) return known;
  let kept = 0;
  try {
    kept = Number(localStorage.getItem(keyOf(column)));
  } catch {
    // Storage is turned off, so it lasts until they reload.
  }
  const width = kept ? within(column, kept) : column.start;
  widths.set(column.name, width);
  return width;
}

function change(column: Column, width: number) {
  widths.set(column.name, within(column, width));
  for (const listener of listeners) listener();
}

function keep(column: Column) {
  try {
    localStorage.setItem(keyOf(column), String(read(column)));
  } catch {
    // As above.
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useWidth(column: Column) {
  return useSyncExternalStore(
    subscribe,
    () => read(column),
    () => column.start,
  );
}

/**
 * The edge to drag, placed right after its column. Arrow keys move it too, and
 * a double click puts it back.
 */
export function ResizeHandle({
  column,
  className,
}: {
  column: Column;
  className?: string;
}) {
  const width = useWidth(column);
  const from = useRef<{ x: number; width: number } | null>(null);

  const set = (next: number) => {
    change(column, next);
    keep(column);
  };
  const stop = () => {
    if (!from.current) return;
    from.current = null;
    keep(column);
  };

  return (
    // biome-ignore lint/a11y/useSemanticElements: an hr can't be dragged or hold the line
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label={column.label}
      aria-valuenow={width}
      aria-valuemin={column.min}
      aria-valuemax={column.max}
      tabIndex={0}
      onPointerDown={(event: PointerEvent<HTMLDivElement>) => {
        if (event.button !== 0) return;
        // As wide as it is on screen, which a small window may have cut short.
        const shown =
          event.currentTarget.previousElementSibling?.getBoundingClientRect()
            .width;
        from.current = { x: event.clientX, width: shown || width };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        if (!from.current) return;
        change(column, from.current.width + event.clientX - from.current.x);
      }}
      onPointerUp={stop}
      onLostPointerCapture={stop}
      onDoubleClick={() => set(column.start)}
      onKeyDown={(event) => {
        if (event.key === "ArrowLeft") set(width - STEP);
        else if (event.key === "ArrowRight") set(width + STEP);
        else return;
        event.preventDefault();
      }}
      className={cn(
        // Mostly past the edge, so it doesn't cover the column's scrollbar.
        "group/resize relative z-10 -mr-2 w-2 shrink-0 cursor-col-resize touch-none outline-none select-none",
        className,
      )}
    >
      <span className="absolute inset-y-0 left-0 w-0.5 bg-primary opacity-0 transition-opacity group-hover/resize:opacity-60 group-focus-visible/resize:opacity-100 group-active/resize:opacity-100" />
    </div>
  );
}
