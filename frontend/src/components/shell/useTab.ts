"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

/** The open part of a page, kept in the address so it can be linked to. */
export function useTab<T extends string>(tabs: readonly T[]) {
  const asked = useSearchParams().get("tab") as T | null;
  const pathname = usePathname();
  const router = useRouter();
  const tab = asked && tabs.includes(asked) ? asked : tabs[0];
  return [
    tab,
    (next: T) => router.replace(`${pathname}?tab=${next}`, { scroll: false }),
  ] as const;
}
