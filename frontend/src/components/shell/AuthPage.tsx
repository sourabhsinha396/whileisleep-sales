import { Check } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Avatar } from "@/components/shell/Avatar";
import { LogoMark } from "@/components/shell/LogoMark";
import { ThemeToggle } from "@/lib/theme";

export function AuthPage({ children }: { children: ReactNode }) {
  return (
    <main className="grid min-h-0 flex-1 overflow-y-auto bg-background lg:grid-cols-[1fr_1.1fr]">
      <section className="flex min-h-full flex-col px-6 py-5 sm:px-10">
        <header className="flex items-center justify-between">
          <Link
            href="/"
            className="flex items-center gap-2 font-semibold tracking-tight"
          >
            <LogoMark className="size-7" />
            whileisleep sales
          </Link>
          <ThemeToggle />
        </header>
        <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center py-10">
          {children}
        </div>
      </section>
      <Example />
    </main>
  );
}

const PEOPLE = [
  { name: "Aisha Rahman", note: "Runs a hiring agency", done: true },
  { name: "Lin Zhao", note: "Launched a scheduling app", done: true },
  { name: "Marek Novak", note: "Growing a support team", done: false },
];

/** What a morning looks like, with made-up people. */
function Example() {
  return (
    <section
      aria-hidden="true"
      className="hidden flex-col justify-center gap-10 bg-[var(--brand)] px-12 py-14 lg:flex xl:px-20"
    >
      <p className="max-w-md text-[34px] leading-[1.12] font-bold tracking-tight text-balance text-white">
        A short list each morning. You press send.
      </p>
      <div className="w-full max-w-md rounded-2xl bg-card p-2 shadow-2xl shadow-black/20">
        {PEOPLE.map((person) => (
          <div
            key={person.name}
            className="flex items-center gap-3.5 rounded-xl px-3 py-2.5 last:bg-primary-soft"
          >
            <Avatar name={person.name} size={40} />
            <p className="min-w-0 flex-1 text-sm">
              <span className="block font-medium">{person.name}</span>
              <span className="text-[13px] text-muted-foreground">
                {person.note}
              </span>
            </p>
            {person.done ? (
              <span className="flex items-center gap-1 rounded-full bg-success-soft px-2.5 py-1 text-xs font-medium text-success">
                <Check className="size-3" />
                Sent
              </span>
            ) : (
              <span className="rounded-full bg-[var(--brand)] px-3 py-1 text-xs font-semibold text-white">
                Open
              </span>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
