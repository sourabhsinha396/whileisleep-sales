import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** The homepage is sheets on a grey ground, one for each part. */
export function Sheet({
  id,
  className,
  children,
}: {
  id?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      className={cn(
        "shadow-card mx-auto max-w-[88rem] scroll-mt-3 rounded-[20px] bg-[var(--sheet)] py-20 sm:py-28",
        className,
      )}
    >
      <div className="mx-auto max-w-6xl px-5 sm:px-8">{children}</div>
    </section>
  );
}

/** Two lines, the second quieter. */
export function Title({ first, second }: { first: string; second: string }) {
  return (
    <h2 className="text-center text-[2.1rem] leading-[1.08] font-medium tracking-[-0.045em] text-balance sm:text-5xl">
      {first}
      <span className="block text-muted-foreground/70">{second}</span>
    </h2>
  );
}
