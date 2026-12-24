import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Footer } from "@/components/landing/Footer";
import { LogoMark } from "@/components/shell/LogoMark";
import { ThemeToggle } from "@/lib/theme";

interface Props {
  title: string;
  /** Written by hand, when the text changes. */
  updated: string;
  facts: { icon: LucideIcon; title: string; text: string }[];
  sections: { id: string; title: string; body: ReactNode }[];
}

/** The short answer first, then the whole text. */
export function PolicyPage({ title, updated, facts, sections }: Props) {
  return (
    <div className="app min-h-0 flex-1 overflow-y-auto">
      <header className="mx-auto flex max-w-[88rem] items-center justify-between px-5 py-3.5 sm:px-7">
        <Link
          href="/"
          className="flex items-center gap-2.5 font-bold tracking-tight"
        >
          <LogoMark className="size-8" />
          whileisleep sales
        </Link>
        <ThemeToggle />
      </header>
      <main className="px-2 pb-2 sm:px-3">
        <div className="shadow-card mx-auto max-w-[88rem] rounded-[20px] bg-[var(--sheet)] px-5 py-14 sm:px-8 sm:py-20">
          <div className="mx-auto max-w-5xl">
            <h1 className="text-[2.6rem] leading-[1.04] font-medium tracking-[-0.05em] sm:text-6xl">
              {title}
            </h1>
            <p className="mt-4 text-sm text-muted-foreground">
              Last updated {updated}
            </p>
            <ul className="mt-10 grid gap-3 sm:grid-cols-3">
              {facts.map(({ icon: Icon, title: fact, text }) => (
                <li key={fact} className="shadow-card rounded-2xl bg-card p-5">
                  <Icon className="size-5 text-primary" aria-hidden="true" />
                  <p className="mt-4 font-semibold">{fact}</p>
                  <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
                    {text}
                  </p>
                </li>
              ))}
            </ul>
            <div className="mt-14 grid gap-14 lg:grid-cols-[13rem_minmax(0,1fr)]">
              <nav aria-label="On this page" className="hidden lg:block">
                <ul className="sticky top-8 flex flex-col gap-3 text-sm text-muted-foreground">
                  {sections.map((s) => (
                    <li key={s.id}>
                      <a href={`#${s.id}`} className="hover:text-foreground">
                        {s.title}
                      </a>
                    </li>
                  ))}
                </ul>
              </nav>
              <div className="flex max-w-2xl flex-col gap-10">
                {sections.map((s) => (
                  <section key={s.id} id={s.id} className="scroll-mt-8">
                    <h2 className="text-xl font-semibold tracking-tight">
                      {s.title}
                    </h2>
                    <div className="mt-3 flex flex-col gap-3 text-[15px] leading-relaxed text-foreground/85 [&_a]:font-medium [&_a]:text-primary [&_a:hover]:underline [&_li]:pl-1 [&_ul]:flex [&_ul]:list-disc [&_ul]:flex-col [&_ul]:gap-2 [&_ul]:pl-5">
                      {s.body}
                    </div>
                  </section>
                ))}
              </div>
            </div>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}

export function MailLink({ email }: { email: string }) {
  return <a href={`mailto:${email}`}>{email}</a>;
}
