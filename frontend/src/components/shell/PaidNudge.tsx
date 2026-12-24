import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { PRICE } from "@/lib/plan";

/** Under what the free plan found: what the paid plan would add. */
export function PaidNudge({
  workspaceKey,
  title,
  children,
}: {
  workspaceKey: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <aside className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-primary-soft p-5 text-left">
      <div className="max-w-md">
        <h2 className="font-semibold">{title}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{children}</p>
      </div>
      <Link
        href={`/w/${workspaceKey}/settings?tab=plan`}
        className="btn btn-primary max-sm:w-full"
      >
        See plans from ${PRICE}
        <ArrowRight aria-hidden="true" />
      </Link>
    </aside>
  );
}
