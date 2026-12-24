"use client";

import Link from "next/link";
import { type FormEvent, useState } from "react";
import { toast } from "sonner";

import { RedditMark } from "@/components/reddit/RedditMark";
import { FormError, TextArea } from "@/components/shell/fields";
import type { ReplyLength, Workspace } from "@/lib/api";
import { useSaveWorkspace } from "@/lib/query";

const LENGTHS: {
  value: ReplyLength;
  title: string;
  about: string;
  example: string;
}[] = [
  {
    value: "short",
    title: "Short",
    about: "1 or 2 sentences",
    example:
      "Pick one small thing you'd use yourself and build it badly this week. You'll learn more from fixing it than from another course.",
  },
  {
    value: "medium",
    title: "Medium",
    about: "3 or 4 sentences",
    example:
      "Pick one small thing you'd use yourself and build it badly this week. You'll learn more from fixing it than from another course. When you get stuck, look up only that one step and go straight back to your own code. After two or three of these, the basics stop feeling like theory.",
  },
  {
    value: "detailed",
    title: "Detailed",
    about: "2 short paragraphs",
    example:
      "Pick one small thing you'd use yourself and build it badly this week. You'll learn more from fixing it than from another course, because every bug shows you exactly which part you don't understand yet. When you get stuck, look up only that one step and go straight back to your own code.\n\nA good first one is a script that renames or sorts files in a folder. It's useful on day one, it's short, and it covers loops, conditions and reading files. Once it works, add one thing it can't do yet, such as undoing the last change. After two or three projects like that, go back to your course and skip whatever you already know.",
  },
];

/** How replies are written, by us and by their agent. */
export function ReplyStyle({ workspace }: { workspace: Workspace }) {
  const [length, setLength] = useState(workspace.reply_length);
  const save = useSaveWorkspace(workspace.key);
  const chosen = LENGTHS.find((one) => one.value === length) ?? LENGTHS[0];
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const instructions = new FormData(event.currentTarget).get("instructions");
    save.mutate(
      { reply_length: length, reply_instructions: String(instructions) },
      {
        onSuccess: () => toast.success("Saved. Your next replies follow this."),
      },
    );
  };
  return (
    <form
      onSubmit={submit}
      className="shadow-card flex flex-col gap-6 rounded-2xl bg-card p-6"
    >
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Length</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {LENGTHS.map(({ value, title, about }) => (
            <label
              key={value}
              className="flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 has-checked:border-primary has-checked:bg-primary-soft has-focus-visible:ring-3 has-focus-visible:ring-primary/30"
            >
              <input
                type="radio"
                name="length"
                checked={length === value}
                onChange={() => setLength(value)}
                className="mt-1 accent-primary"
              />
              <span>
                <span className="block text-sm font-semibold">{title}</span>
                <span className="block text-[13px] text-muted-foreground">
                  {about}
                </span>
              </span>
            </label>
          ))}
        </div>
        <figure className="mt-3 flex gap-3 rounded-xl bg-muted/60 p-4">
          <RedditMark className="size-7 shrink-0" />
          <div className="min-w-0">
            <figcaption className="text-[13px] text-muted-foreground">
              Example reply to "Any advice on learning Python?"
            </figcaption>
            <p
              aria-live="polite"
              className="mt-1 text-sm leading-relaxed whitespace-pre-line"
            >
              {chosen.example}
            </p>
          </div>
        </figure>
      </fieldset>
      <div>
        <TextArea
          label="Your instructions"
          name="instructions"
          defaultValue={workspace.reply_instructions}
          maxLength={1000}
          placeholder="Suggest something free first. End with a question about what they've tried."
        />
        <p className="mt-2 text-[13px] text-muted-foreground">
          Each subreddit's rules still come first. Add your own experience by
          hand before you post, so that it's always true. Your tone and words to
          avoid are under{" "}
          <Link
            href={`/w/${workspace.key}/product?tab=sender`}
            className="font-medium text-primary hover:underline"
          >
            Voice and sender
          </Link>
          .
        </p>
      </div>
      <FormError>{save.error?.message ?? null}</FormError>
      <button
        type="submit"
        disabled={save.isPending}
        className="btn btn-primary self-start"
      >
        Save
      </button>
    </form>
  );
}
