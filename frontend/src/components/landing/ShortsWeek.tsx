import { ArrowUpRight, Play } from "lucide-react";

import { cn } from "@/lib/utils";
import { landing } from "./parts";

/* Each shape is drawn from three sides, light from the left. */
const SHAPES = {
  cube: (
    <>
      <path d="M50 14 86 34 50 54 14 34Z" className="fill-white/90" />
      <path d="M14 34 50 54V94L14 74Z" className="fill-white/60" />
      <path d="M86 34 50 54V94L86 74Z" className="fill-white/30" />
    </>
  ),
  pyramid: (
    <>
      <path d="M50 12 14 74 50 92Z" className="fill-white/80" />
      <path d="M50 12 86 74 50 92Z" className="fill-white/35" />
    </>
  ),
  tower: (
    <>
      <path d="M14 56 32 46 50 56 32 66Z" className="fill-white/90" />
      <path d="M14 56 32 66V94L14 84Z" className="fill-white/60" />
      <path d="M50 56 32 66V94L50 84Z" className="fill-white/30" />
      <path d="M50 24 68 14 86 24 68 34Z" className="fill-white/90" />
      <path d="M50 24 68 34V94L50 84Z" className="fill-white/60" />
      <path d="M86 24 68 34V94L86 84Z" className="fill-white/30" />
    </>
  ),
};

const WEEK: [string, keyof typeof SHAPES, string][] = [
  ["Mon", "cube", "bg-[#4e7dcd]"],
  ["Tue", "tower", "bg-[#2f8f83]"],
  ["Wed", "pyramid", "bg-[#c9743a]"],
  ["Thu", "tower", "bg-[#7463c4]"],
  ["Fri", "cube", "bg-[#b8506e]"],
  ["Sat", "pyramid", "bg-[#3a66b5]"],
  ["Sun", "tower", "bg-[#4b8a4f]"],
];

/** A week of videos. On a phone it's swiped. */
export function ShortsWeek() {
  return (
    <>
      <ul
        aria-hidden="true"
        className="mt-14 flex gap-3 overflow-x-auto pb-2 [scrollbar-width:none] lg:grid lg:grid-cols-7"
      >
        {WEEK.map(([day, shape, colour], i) => (
          <li key={day} className="w-32 shrink-0 text-center lg:w-auto">
            <div
              className={cn(
                "relative grid aspect-[9/16] place-items-center overflow-hidden rounded-2xl",
                colour,
              )}
            >
              <svg
                viewBox="0 0 100 100"
                className="float w-3/5"
                style={landing(i * -700)}
                role="presentation"
              >
                {SHAPES[shape]}
              </svg>
              <Play className="absolute top-3 right-3 size-3.5 fill-white/80 text-transparent" />
              <span className="absolute inset-x-3 bottom-3 h-1 rounded-full bg-white/25">
                <span
                  className="block h-full rounded-full bg-white/90"
                  style={{ width: `${30 + ((i * 23) % 60)}%` }}
                />
              </span>
            </div>
            <p className="mt-2.5 text-sm text-muted-foreground">{day}</p>
          </li>
        ))}
      </ul>
      <p className="mt-8 flex flex-wrap items-center justify-center gap-x-5 gap-y-3 text-sm text-muted-foreground">
        We plan them with you and make them. Part of Pro.
        <a
          href="https://www.youtube.com/shorts/-cxvvfx4GP8"
          target="_blank"
          rel="noreferrer"
          className="flex items-center gap-1 font-semibold text-primary hover:underline"
        >
          Watch one
          <ArrowUpRight className="size-4" aria-hidden="true" />
        </a>
      </p>
    </>
  );
}
