"use client";

import {
  ArrowRight,
  CalendarDays,
  Clapperboard,
  Hand,
  Users,
} from "lucide-react";
import Link from "next/link";

import { PageHeader } from "@/components/shell/PageHeader";
import { PLANS } from "@/lib/plan";
import { useMe, useWorkspace } from "@/lib/query";

const YOUTUBE = "https://www.youtube-nocookie.com/embed";
const EXAMPLES = [
  {
    src: `${YOUTUBE}/-cxvvfx4GP8?rel=0&playsinline=1`,
    title: "How Nvidia can find a chip's location",
  },
  {
    src: "https://www.instagram.com/reel/DhTAjvBqAjf/embed/",
    title: "Yellow number plates for delivery riders",
  },
  {
    src: `${YOUTUBE}/zoxqVJPyaI4?rel=0&playsinline=1`,
    title: "Delimitation and gerrymandering",
  },
];

const STEPS = [
  {
    icon: Users,
    title: "We sit down with you",
    text: "You tell our team about your product and who you want to reach.",
  },
  {
    icon: CalendarDays,
    title: "We plan the calendar",
    text: "Together we pick the topics, and the day for each video.",
  },
  {
    icon: Clapperboard,
    title: "We make a video for every day",
    text: "Our team makes each one in Blender. You don't need any 3D skills.",
  },
];

/** 3D videos that our team makes for people on Pro. Planned by email, so nothing is stored here. */
export function ShortsPage({
  workspaceKey,
  email,
}: {
  workspaceKey: string;
  email: string;
}) {
  const { data: me } = useMe();
  const { data: workspace } = useWorkspace(workspaceKey);
  const onPro = Boolean(me?.paid && me.plan === "pro");
  const subject = encodeURIComponent(
    `3D Shorts for ${workspace?.name || "my product"}`,
  );
  return (
    <>
      <PageHeader
        title={`3D Shorts for ${workspace?.name || "you"}`}
        description="Short vertical videos, made in Blender by our team"
      />
      <div className="flex w-full max-w-4xl flex-col gap-6 p-4 md:p-6">
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-primary-soft p-6">
          <div className="max-w-md">
            <h2 className="text-xl font-bold tracking-tight">
              A 3D video for every day of your subscription
            </h2>
            <p className="mt-1.5 text-sm text-muted-foreground">
              {onPro
                ? `It's part of your Pro plan. Write to us at ${email}, and we'll find a time to plan your topics and calendar.`
                : `Part of Pro, $${PLANS.pro.price} a month. Our team plans the topics and the calendar with you, then makes the videos.`}
            </p>
          </div>
          {!me ? null : onPro ? (
            <a
              href={`mailto:${email}?subject=${subject}`}
              className="btn btn-primary max-sm:w-full"
            >
              Plan my videos
              <ArrowRight aria-hidden="true" />
            </a>
          ) : (
            <Link
              href={`/w/${workspaceKey}/settings?tab=plan`}
              className="btn btn-primary max-sm:w-full"
            >
              See the Pro plan
              <ArrowRight aria-hidden="true" />
            </Link>
          )}
        </section>

        <section>
          <h2 className="font-semibold">Examples</h2>
          <ul className="mt-3 grid gap-4 sm:grid-cols-3">
            {EXAMPLES.map(({ src, title }) => (
              <li key={src} className="mx-auto w-full max-w-72">
                {/* YouTube only plays when it's told which site asks. */}
                <iframe
                  src={src}
                  title={title}
                  loading="lazy"
                  // Instagram puts its buttons below the video, and they would add a scrollbar.
                  scrolling="no"
                  allow="encrypted-media; fullscreen; picture-in-picture"
                  allowFullScreen
                  referrerPolicy="strict-origin-when-cross-origin"
                  className="shadow-card aspect-9/16 w-full rounded-2xl bg-black"
                />
                <p className="mt-2 text-sm font-medium">{title}</p>
              </li>
            ))}
          </ul>
        </section>

        <section className="shadow-card flex gap-4 rounded-2xl bg-card p-6">
          <Hand
            className="mt-0.5 size-5 shrink-0 text-primary"
            aria-hidden="true"
          />
          <div>
            <h2 className="font-semibold">
              Made by people, with some help from AI
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Each video takes human work in Blender, and AI helps along the
              way. So far, YouTube and Instagram haven't labelled ours as
              AI-generated.
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              I currently have 4 contractual employees making videos, and we can
              scale up if we get more Pro customers.
            </p>
          </div>
        </section>

        <section className="shadow-card rounded-2xl bg-card p-6">
          <h2 className="font-semibold">How it works</h2>
          <ol className="mt-4 grid gap-5 sm:grid-cols-3">
            {STEPS.map(({ icon: Icon, title, text }) => (
              <li key={title}>
                <Icon className="size-5 text-primary" aria-hidden="true" />
                <h3 className="mt-2 text-sm font-medium">{title}</h3>
                <p className="mt-1 text-[13px] text-muted-foreground">{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </>
  );
}
