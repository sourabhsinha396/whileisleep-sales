import { Check } from "lucide-react";
import Link from "next/link";

import { PLAN, VIDEOS_PER_TOPIC } from "@/lib/plan";
import { cn } from "@/lib/utils";

const number = (n: number) => n.toLocaleString("en");

/** The most of each when the credits go on that alone, which the line under the cards says. */
const finds = ({ most }: typeof PLAN) => [
  `Up to ${number(most.emails)} emails`,
  `Outliers in ${number(most.topics * VIDEOS_PER_TOPIC)} YouTube videos`,
  `Up to ${number(most.reddit)} Reddit posts to answer`,
  `Up to ${number(most.x)} popular X posts`,
];

const CARDS = [
  {
    name: "Free",
    price: 0,
    gets: [
      "Unlimited outreach by your Agent",
      "Your agent e.g. Claude/ChatGPT",
      "Your API Keys for every platform you need",
    ],
  },
  {
    name: "Paid",
    price: PLAN.price,
    gets: [...finds(PLAN), "Your agent can do mostly everything"],
    best: true,
  },
];

export function Pricing({ href }: { href: string }) {
  return (
    <>
      <ul className="mx-auto mt-14 grid max-w-3xl gap-3 md:grid-cols-2">
        {CARDS.map(({ name, price, gets, best }) => (
          <li
            key={name}
            className={cn(
              "flex flex-col rounded-2xl bg-card p-6 sm:p-7",
              best ? "ring-2 ring-primary" : "shadow-card",
            )}
          >
            <h3 className="font-semibold">{name}</h3>
            <p className="mt-3 text-5xl font-medium tracking-[-0.04em]">
              ${price}
              <span className="ml-1.5 text-sm tracking-normal text-muted-foreground">
                {price ? "a month" : "to start"}
              </span>
            </p>
            <ul className="mt-7 mb-8 flex flex-1 flex-col gap-3 text-sm">
              {gets.map((line) => (
                <li key={line} className="flex gap-2.5">
                  <Check
                    className="mt-0.5 size-4 shrink-0 text-success"
                    aria-hidden="true"
                  />
                  {line}
                </li>
              ))}
            </ul>
            <Link
              href={href}
              className={cn("btn h-11!", best ? "btn-primary" : "btn-plain")}
            >
              {price ? "Get the paid plan" : "Start free"}
            </Link>
          </li>
        ))}
      </ul>
      <p className="mt-6 text-center text-sm text-muted-foreground">
        Spend your monthly credits on any mix. Each number is the most if they
        all go on that.
        <span className="mt-1 block">
          Ask at any time, and we refund the credits you haven't used.
        </span>
      </p>
    </>
  );
}
