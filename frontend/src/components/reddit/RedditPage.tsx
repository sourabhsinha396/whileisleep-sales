"use client";

import { Check, Hash, MessagesSquare, PenLine, RefreshCw } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Empty } from "@/components/outreach/TodayPage";
import { PostRow } from "@/components/reddit/PostRow";
import { RedditMark } from "@/components/reddit/RedditMark";
import { ReplyStyle } from "@/components/reddit/ReplyStyle";
import { Subreddits } from "@/components/reddit/Subreddits";
import { FormError } from "@/components/shell/fields";
import { MonthUse } from "@/components/shell/MonthUse";
import { PageHeader } from "@/components/shell/PageHeader";
import { PaidNudge } from "@/components/shell/PaidNudge";
import { SideTabs } from "@/components/shell/SideTabs";
import { useTab } from "@/components/shell/useTab";
import { call, type PostStatus, type Reddit, type RedditPost } from "@/lib/api";
import { AT_MOST } from "@/lib/plan";
import { useChange, useReddit, useWorkspace } from "@/lib/query";

const TABS = ["posts", "replied", "style", "subreddits"] as const;

export function RedditPage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  // The first is open to begin with. null once they closed it.
  const [chosen, setChosen] = useState<number | null>();
  const { data } = useReddit(workspaceKey);
  const { data: workspace } = useWorkspace(workspaceKey);
  const product = workspace?.name;
  const look = useChange(workspaceKey, () =>
    call<Reddit>("POST", `/workspaces/${workspaceKey}/reddit/search`),
  );
  const move = useChange(
    workspaceKey,
    ({ id, status }: { id: number; status: PostStatus }) =>
      call("POST", `/workspaces/${workspaceKey}/reddit/posts/${id}`, {
        status,
      }),
  );

  const all = data?.posts.filter((post) => post.status === "waiting") ?? [];
  const waiting = [
    ...all.filter((post) => post.mention),
    ...all.filter((post) => !post.mention),
  ];
  // Where naming the product is an honest answer.
  const asking = waiting.filter((post) => post.mention);
  const rest = waiting.filter((post) => !post.mention);
  const replied = data?.posts.filter((post) => post.status === "replied") ?? [];
  const open =
    chosen === null
      ? undefined
      : (waiting.find((post) => post.id === chosen) ?? waiting[0]);
  const looking = Boolean(data?.looking) || look.isPending;

  const finish = async (post: RedditPost, status: PostStatus) => {
    const next = waiting[waiting.indexOf(post) + 1] ?? waiting[0];
    try {
      await move.mutateAsync({ id: post.id, status });
    } catch (error) {
      toast.error((error as Error).message);
      return;
    }
    setChosen(next.id);
    toast(status === "replied" ? "Marked as replied" : "Skipped", {
      action: {
        label: "Undo",
        onClick: () => move.mutate({ id: post.id, status: "waiting" }),
      },
    });
  };

  const button = (
    <button
      type="button"
      disabled={looking}
      // Shown even when they can't, so that they know it's there. Then it says why.
      onClick={() =>
        data?.blocked ? toast(data.blocked) : look.mutate(undefined)
      }
      className={`btn ${waiting.length ? "btn-plain" : "btn-primary"}`}
    >
      <RefreshCw className={looking ? "animate-spin" : ""} aria-hidden="true" />
      {looking ? "Looking" : waiting.length ? "Find new posts" : "Find posts"}
    </button>
  );
  // Only the paid plan has a month of credits.
  const nudge =
    data && !data.month ? (
      <PaidNudge workspaceKey={workspaceKey} title="Get new posts every day">
        Up to {AT_MOST.reddit} a month, each with a reply written for{" "}
        {product ?? "your product"}.
      </PaidNudge>
    ) : null;
  const group = (title: string, posts: RedditPost[]) =>
    posts.length ? (
      <section>
        {title ? <h2 className="mb-3 px-1 font-semibold">{title}</h2> : null}
        <div className="shadow-card divide-y overflow-hidden rounded-2xl bg-card">
          {posts.map((post) => (
            <PostRow
              key={post.id}
              workspaceKey={workspaceKey}
              post={post}
              rules={
                data?.subreddits.find((s) => s.name === post.subreddit)
                  ?.rules ?? ""
              }
              open={post === open}
              onToggle={() => setChosen(post === open ? null : post.id)}
              onFinish={(status) => finish(post, status)}
            />
          ))}
        </div>
      </section>
    ) : null;

  return (
    <SideTabs
      title="Reddit"
      value={tab}
      onValueChange={setTab}
      tabs={[
        {
          value: "posts",
          label: "To answer",
          icon: MessagesSquare,
          count: data && waiting.length,
        },
        {
          value: "replied",
          label: "Replied",
          icon: Check,
          count: data && replied.length,
        },
        { value: "style", label: "Reply style", icon: PenLine },
        {
          value: "subreddits",
          label: "Subreddits",
          icon: Hash,
          count: data?.subreddits.length,
        },
      ]}
    >
      {!data ? null : tab === "subreddits" ? (
        <>
          <PageHeader title="Subreddits" description="Where your buyers talk" />
          <Page>
            <Subreddits workspaceKey={workspaceKey} data={data} />
          </Page>
        </>
      ) : tab === "style" ? (
        <>
          <PageHeader
            title="Reply style"
            description="Your next replies are written this way, by us and by your agent"
          />
          <Page>{workspace ? <ReplyStyle workspace={workspace} /> : null}</Page>
        </>
      ) : tab === "replied" ? (
        <>
          <PageHeader title="Replied" />
          {replied.length ? (
            <Page>
              {replied.map((one) => (
                <Replied key={one.id} post={one} />
              ))}
            </Page>
          ) : (
            <Empty title="No replies yet">
              Once you post a reply, it shows here with what you wrote.
            </Empty>
          )}
        </>
      ) : waiting.length ? (
        <>
          <PageHeader
            title={`Best posts for ${product ?? "you"} to reply to`}
            description="Written by people like your buyers. Your reply is ready, and you post it yourself."
          >
            <MonthUse month={data.month} />
            {button}
          </PageHeader>
          <div className="flex w-full max-w-3xl flex-col gap-6 p-4 md:p-6">
            <FormError>{look.error?.message ?? null}</FormError>
            {group(
              rest.length
                ? `Asking for something like ${product ?? "yours"}`
                : "",
              asking,
            )}
            {group(
              asking.length ? "More questions from your buyers" : "",
              rest,
            )}
            {nudge}
          </div>
        </>
      ) : (
        <div className="m-auto flex max-w-sm flex-col items-center px-6 py-16 text-center">
          <h1 className="text-lg font-bold tracking-tight">
            {looking
              ? "Reading Reddit"
              : replied.length
                ? "All answered"
                : "Answer people who need you"}
          </h1>
          <p className="mt-1.5 mb-5 text-sm text-muted-foreground">
            {looking
              ? "We pick the posts that fit and write a reply for each. This takes about a minute."
              : data.blocked ||
                data.note ||
                (data.subreddits.length
                  ? "We look through the last 3 days of your subreddits, pick the posts that fit and write a reply for each."
                  : "We choose the subreddits your buyers are in, pick the posts that fit and write a reply for each. Know better ones? Add them under Subreddits first.")}
          </p>
          {data.blocked && !looking ? null : button}
          <span className="mt-3">
            <MonthUse month={data.month} />
          </span>
          <FormError>{look.error?.message ?? null}</FormError>
          {data.blocked && !looking ? nudge : null}
        </div>
      )}
    </SideTabs>
  );
}

function Replied({ post }: { post: RedditPost }) {
  return (
    <article className="shadow-card flex gap-3 rounded-2xl bg-card p-5">
      <RedditMark className="size-9 shrink-0" />
      <div className="min-w-0 flex-1">
        <h2 className="text-[15px] leading-snug font-semibold">
          <a
            href={post.url}
            target="_blank"
            rel="noreferrer"
            className="hover:text-primary"
          >
            {post.title}
          </a>
        </h2>
        <p className="mt-0.5 text-[13px] text-muted-foreground">
          r/{post.subreddit}
        </p>
        {post.reply ? (
          <p className="mt-2 text-sm leading-relaxed whitespace-pre-line text-muted-foreground">
            {post.reply}
          </p>
        ) : null}
      </div>
    </article>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex w-full max-w-3xl flex-col gap-4 p-4 md:p-6">
      {children}
    </div>
  );
}
