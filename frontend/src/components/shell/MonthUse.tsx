import type { MonthUse as Use } from "@/lib/api";

/** The one balance that emails, Reddit, X and YouTube share. Nothing where none are used. */
export function MonthUse({ month }: { month: Use | null }) {
  if (!month) return null;
  return (
    <span
      className={`text-[13px] tabular-nums ${month.used >= month.limit ? "text-warning" : "text-muted-foreground"}`}
    >
      {month.used} of {month.limit} credits used this month
    </span>
  );
}
