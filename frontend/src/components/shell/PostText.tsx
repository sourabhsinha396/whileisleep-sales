"use client";

import { useState } from "react";

import { cn } from "@/lib/utils";

/** About three lines. */
const SHORT = 240;
const SHORT_ON_PHONES = 100;

/** The first three lines, and the rest when they ask. */
export function PostText({ text }: { text: string }) {
  const [whole, setWhole] = useState(false);
  return (
    <>
      <p
        className={cn(
          "text-[15px] leading-relaxed break-words",
          whole ? "whitespace-pre-line" : "line-clamp-3",
        )}
      >
        <WithLinks text={text} />
      </p>
      {text.length > SHORT_ON_PHONES ? (
        <button
          type="button"
          aria-expanded={whole}
          onClick={() => setWhole(!whole)}
          className={cn(
            "text-[13px] font-medium text-primary hover:underline",
            text.length <= SHORT && "sm:hidden",
          )}
        >
          {whole ? "Show less" : "Show more"}
        </button>
      ) : null}
    </>
  );
}

/** Links by the name of their site, instead of a long address. */
function WithLinks({ text }: { text: string }) {
  return text.split(/(https?:\/\/[^\s)\]]+)/).map((part, n) => {
    if (!URL.canParse(part) || !part.startsWith("http")) return part;
    const site = new URL(part).hostname.replace(/^www\./, "");
    return (
      <a
        // biome-ignore lint/suspicious/noArrayIndexKey: the text never changes order
        key={n}
        href={part}
        target="_blank"
        rel="noreferrer"
        className="text-primary hover:underline"
      >
        {site === "t.co" ? "link" : site}
      </a>
    );
  });
}
