import {
  ArrowRight,
  type LucideIcon,
  Search,
  Timer,
  Video,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { DemoCalendar } from "@/components/landing/DemoCalendar";
import { Footer } from "@/components/landing/Footer";
import { Nav } from "@/components/landing/Nav";

export const metadata: Metadata = {
  title: "Book a demo · whileisleep sales",
  description:
    "Pick a time for a 20 minute call. We find companies for your product while you watch.",
};

const CALL: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: Timer, title: "20 minutes", text: "On video, with a person." },
  {
    icon: Search,
    title: "Your product, not a sample",
    text: "We find companies for it while you watch.",
  },
  {
    icon: Video,
    title: "Your questions first",
    text: "No slides.",
  },
];

export default function DemoPage() {
  return (
    <div className="app min-h-0 flex-1 overflow-y-auto">
      <Nav />
      <main className="px-2 pb-2 sm:px-3">
        <div className="shadow-card mx-auto max-w-[88rem] rounded-[20px] bg-[var(--sheet)] px-5 py-12 sm:px-8 sm:py-16">
          <div className="mx-auto grid max-w-6xl gap-10 lg:grid-cols-[19rem_minmax(0,1fr)] lg:gap-12">
            <div className="lg:sticky lg:top-8 lg:self-start">
              <h1 className="text-[2.6rem] leading-[1.04] font-medium tracking-[-0.05em] sm:text-5xl">
                Book a demo.
                <span className="block text-muted-foreground/70">
                  Pick a time.
                </span>
              </h1>
              <ul className="mt-9 flex flex-col gap-5">
                {CALL.map(({ icon: Icon, title, text }) => (
                  <li key={title} className="flex gap-3.5">
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-primary-soft text-primary">
                      <Icon className="size-[18px]" aria-hidden="true" />
                    </span>
                    <span>
                      <span className="block font-semibold">{title}</span>
                      <span className="block text-sm text-muted-foreground">
                        {text}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
              <p className="mt-9 border-t pt-5 text-sm text-muted-foreground">
                Rather try it yourself?{" "}
                <Link
                  href="/signup"
                  className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
                >
                  Start free
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </Link>
              </p>
            </div>
            <DemoCalendar />
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
