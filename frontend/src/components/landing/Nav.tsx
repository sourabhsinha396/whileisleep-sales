"use client";

import Link from "next/link";

import { LogoMark } from "@/components/shell/LogoMark";
import { useMe } from "@/lib/query";
import { ThemeToggle } from "@/lib/theme";

const PARTS = [
  ["How it works", "#demo"],
  ["Pricing", "#pricing"],
];

/** The bar on top of the homepage and the pages beside it. `home` when its parts are on this page. */
export function Nav({ home = false }: { home?: boolean }) {
  const signedIn = Boolean(useMe().data);
  return (
    <header className="mx-auto flex max-w-[88rem] items-center gap-2 px-5 py-3.5 sm:px-7">
      <Link
        href="/"
        className="flex items-center gap-2.5 font-bold tracking-tight"
      >
        <LogoMark className="size-8" />
        <span>
          <span className="max-sm:sr-only">whileisleep</span>
        </span>
      </Link>
      <nav aria-label="Main" className="ml-5 flex max-md:hidden">
        {PARTS.map(([label, part]) => (
          // Not a Link: a part of the homepage is the browser's to scroll to.
          <a
            key={part}
            href={home ? part : `/${part}`}
            className="btn btn-quiet px-3!"
          >
            {label}
          </a>
        ))}
        <Link href="/demo" className="btn btn-quiet px-3!">
          Book a demo
        </Link>
      </nav>
      <span className="ml-auto" />
      <ThemeToggle />
      {signedIn ? null : (
        <Link href="/login" className="btn btn-quiet">
          Log in
        </Link>
      )}
      <Link
        href={signedIn ? "/app" : "/signup"}
        className="btn btn-plain max-sm:hidden"
      >
        {signedIn ? "Open the app" : "Start free"}
      </Link>
    </header>
  );
}
