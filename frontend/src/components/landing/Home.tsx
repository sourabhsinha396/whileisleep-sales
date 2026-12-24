"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { ConnectDemo } from "@/components/landing/ConnectDemo";
import { Footer } from "@/components/landing/Footer";
import { Pricing } from "@/components/landing/Pricing";
import { ProductDemo } from "@/components/landing/ProductDemo";
import { Sheet, Title } from "@/components/landing/Sheet";
import { ShortsWeek } from "@/components/landing/ShortsWeek";
import { Sleeper } from "@/components/landing/Sleeper";
import { Tiles } from "@/components/landing/Tiles";
import { LogoMark } from "@/components/shell/LogoMark";
import { useMe } from "@/lib/query";
import { ThemeToggle } from "@/lib/theme";

const QUESTIONS = [
  {
    q: "Which agents does it work with?",
    a: "Claude, ChatGPT, Grok, Gemini CLI, Cursor, VS Code, Mistral, and any other that can use an MCP server. Claude Code and Codex too. You sign in through the browser, with no key to copy.",
  },
  {
    q: "Do I need an agent?",
    a: "No. We can pick people for you, or you name a company, and you write the email yourself.",
  },
  {
    q: "Where do the addresses come from?",
    a: "From the company's own website, or from a directory of people at companies. We show which, and check that the address exists before we send to it.",
  },
  {
    q: "What if someone says no?",
    a: "They're blocked for good, and your agent can't write to them again.",
  },
];

// Each can add an MCP server and sign in to it. Claude Code and Codex go under Claude and ChatGPT.
const AGENTS = [
  "Claude",
  "ChatGPT",
  "Grok",
  "Gemini CLI",
  "Cursor",
  "VS Code",
  "Mistral",
];

const NAV = [
  ["How it works", "#demo"],
  ["Pricing", "#pricing"],
];

function Start({ signedIn }: { signedIn: boolean }) {
  return (
    <Link
      href={signedIn ? "/app" : "/signup"}
      className="btn btn-primary h-11! px-5!"
    >
      {signedIn ? "Open the app" : "Start free"}
      <ArrowRight aria-hidden="true" />
    </Link>
  );
}

export function Home() {
  const signedIn = Boolean(useMe().data);
  const start = signedIn ? "/app" : "/signup";
  return (
    <div className="app min-h-0 flex-1 overflow-x-hidden overflow-y-auto">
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
          {NAV.map(([label, href]) => (
            // Not a Link: a part of this page is the browser's to scroll to.
            <a key={href} href={href} className="btn btn-quiet px-3!">
              {label}
            </a>
          ))}
        </nav>
        <span className="ml-auto" />
        <ThemeToggle />
        {signedIn ? null : (
          <Link href="/login" className="btn btn-quiet">
            Log in
          </Link>
        )}
        <Link href={start} className="btn btn-plain max-sm:hidden">
          {signedIn ? "Open the app" : "Start free"}
        </Link>
      </header>

      <main className="space-y-2 px-2 pb-2 sm:space-y-3 sm:px-3 sm:pb-3">
        <Sheet className="pt-16! pb-5! sm:pt-24! sm:pb-8!">
          <div className="text-center">
            <h1 className="mx-auto max-w-3xl text-[2.6rem] leading-[1.04] font-medium tracking-[-0.05em] text-balance sm:text-6xl lg:text-[4.25rem]">
              Your agent finds leads.
              <span className="block text-muted-foreground/70">
                You press send.
              </span>
            </h1>
            <p className="mt-6 text-[17px] text-muted-foreground">
              The Claude or ChatGPT you already have finds the buyers and writes
              the emails.
            </p>
            <div className="mt-8 flex justify-center">
              <Start signedIn={signedIn} />
            </div>
          </div>
          <div id="demo" className="mt-14 scroll-mt-6 sm:mt-16">
            <ProductDemo />
          </div>
        </Sheet>

        {/* The rings reach past the sheet, so it clips them. */}
        <Sheet className="overflow-hidden pb-12! sm:pb-16!">
          <div className="relative z-10">
            <Title first="Relevant Outreach." second="While You Sleep." />
          </div>
          <div className="mt-24 flex justify-center">
            <Sleeper />
          </div>
        </Sheet>

        <Sheet id="connect">
          <div className="grid items-center gap-12 lg:grid-cols-[5fr_6fr] lg:gap-16">
            <div className="max-lg:text-center">
              <h2 className="text-[2.1rem] leading-[1.08] font-medium tracking-[-0.045em] text-balance sm:text-5xl">
                Connect your agent.
              </h2>
              <span className="block text-2xl text-muted-foreground/70">
                Leave the rest to it.
              </span>
              <ul
                aria-label="Works with"
                className="mt-8 flex flex-wrap gap-2 max-lg:justify-center"
              >
                {AGENTS.map((name) => (
                  <li
                    key={name}
                    className="shadow-card rounded-full bg-card px-4 py-2 text-sm font-medium"
                  >
                    {name}
                  </li>
                ))}
              </ul>
            </div>
            <ConnectDemo />
          </div>
        </Sheet>

        <Sheet id="pricing">
          <Title first="Start free." second="Upgrade when you need more." />
          <Pricing href={start} />
        </Sheet>

        <Sheet id="promises">
          <Title first="It does the looking." second="You keep the say." />
          <Tiles />
        </Sheet>

        <Sheet id="shorts">
          <Title first="A 3D video." second="Every day." />
          <ShortsWeek />
        </Sheet>

        <Sheet id="questions">
          <div className="mx-auto max-w-2xl">
            <Title first="Good to know" second="before you start." />
            <div className="shadow-card mt-12 divide-y rounded-2xl bg-card">
              {QUESTIONS.map(({ q, a }) => (
                <details key={q} className="group px-6">
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-5 font-medium [&::-webkit-details-marker]:hidden">
                    {q}
                    <ArrowRight
                      className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90"
                      aria-hidden="true"
                    />
                  </summary>
                  <p className="pb-5 text-muted-foreground">{a}</p>
                </details>
              ))}
            </div>
          </div>
        </Sheet>

        <Sheet>
          <Title first="Who needs you" second="this week?" />
          <div className="mt-8 flex justify-center">
            <Start signedIn={signedIn} />
          </div>
        </Sheet>
      </main>

      <Footer />
    </div>
  );
}
