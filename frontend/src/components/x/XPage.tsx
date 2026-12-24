"use client";

import { RefreshCw, Search, SquarePen, TrendingUp } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

import { Empty } from "@/components/outreach/TodayPage";
import { MonthUse } from "@/components/shell/MonthUse";
import { PageHeader } from "@/components/shell/PageHeader";
import { PaidNudge } from "@/components/shell/PaidNudge";
import { SideTabs } from "@/components/shell/SideTabs";
import { useSayNew } from "@/components/shell/useSayNew";
import { useTab } from "@/components/shell/useTab";
import { DraftCard } from "@/components/x/DraftCard";
import { PostCard } from "@/components/x/PostCard";
import { XSearches } from "@/components/x/XSearches";
import { call, type XPage as Data, type XDraft } from "@/lib/api";
import { AT_MOST } from "@/lib/plan";
import { useChange, useWorkspace, useX } from "@/lib/query";

const TABS = ["posts", "drafts", "searches"] as const;
const TITLES = {
  drafts: "Drafts",
  searches: "Topics and accounts",
};
const ABOUT = {
  posts:
    "People liked these this week. A good reply puts you in front of them.",
  drafts: "Read each one, then post it on X yourself.",
  searches: undefined,
};

export function XPage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  const { data } = useX(workspaceKey);
  const product = useWorkspace(workspaceKey).data?.name ?? "your product";
  return (
    <SideTabs
      title="X"
      value={tab}
      onValueChange={setTab}
      tabs={[
        {
          value: "posts",
          label: "Posts",
          icon: TrendingUp,
          count: data?.posts.length,
        },
        {
          value: "drafts",
          label: TITLES.drafts,
          icon: SquarePen,
          count: data?.drafts.length,
        },
        {
          value: "searches",
          label: "Searches",
          icon: Search,
          count: data?.searches.length,
        },
      ]}
    >
      <PageHeader
        title={tab === "posts" ? `Popular X posts for ${product}` : TITLES[tab]}
        description={ABOUT[tab]}
      >
        {data && tab !== "drafts" ? <MonthUse month={data.month} /> : null}
        {tab === "posts" && data?.posts.length ? (
          <FindNew workspaceKey={workspaceKey} data={data} />
        ) : null}
      </PageHeader>
      {data ? (
        <div className="flex w-full max-w-3xl flex-col gap-4 p-4 md:p-6">
          {tab === "searches" ? (
            <XSearches workspaceKey={workspaceKey} data={data} />
          ) : tab === "posts" ? (
            <>
              <Posts workspaceKey={workspaceKey} data={data} />
              {data.month ||
              data.looking ||
              !(data.posts.length || data.blocked) ? null : (
                <PaidNudge
                  workspaceKey={workspaceKey}
                  title="Join new conversations every day"
                >
                  We search up to {AT_MOST.x} popular posts a month, and keep
                  the ones worth a reply from {product}.
                </PaidNudge>
              )}
            </>
          ) : (
            <Drafts workspaceKey={workspaceKey} drafts={data.drafts} />
          )}
        </div>
      ) : null}
    </SideTabs>
  );
}

function FindNew({
  workspaceKey,
  data,
  first = false,
}: {
  workspaceKey: string;
  data: Data;
  first?: boolean;
}) {
  const start = useChange(workspaceKey, () =>
    call("POST", `/workspaces/${workspaceKey}/x/look`),
  );
  const busy = start.isPending || data.looking;
  const sayNew = useSayNew({
    busy,
    items: data.posts,
    note: data.note,
    one: "post",
    nothing: "Nothing new that fits this time.",
  });
  return (
    <button
      type="button"
      disabled={busy}
      // Shown even when they can't, so that they know it's there. Then it says why.
      onClick={() =>
        data.blocked
          ? toast(data.blocked)
          : start.mutate(undefined, {
              onSuccess: sayNew,
              onError: (error) => toast(error.message),
            })
      }
      className={`btn ${first ? "btn-primary" : "btn-plain"}`}
    >
      <RefreshCw className={busy ? "animate-spin" : ""} aria-hidden="true" />
      {busy ? "Looking" : first ? "Find posts" : "Find new posts"}
    </button>
  );
}

function Posts({ workspaceKey, data }: { workspaceKey: string; data: Data }) {
  if (!data.posts.length)
    return (
      <Empty
        title={data.looking ? "Finding posts for you" : "Join the talk on X"}
      >
        {data.looking
          ? "We look for what your buyers talk about, and keep the posts worth a reply. This takes about a minute."
          : data.blocked ||
            data.note ||
            "We look for what your buyers talk about, and keep the posts worth a reply."}
        {data.looking || data.blocked ? null : (
          <span className="mt-5 flex justify-center">
            <FindNew workspaceKey={workspaceKey} data={data} first />
          </span>
        )}
      </Empty>
    );
  return data.posts.map((post) => (
    <PostCard key={post.id} workspaceKey={workspaceKey} post={post} />
  ));
}

function Drafts({
  workspaceKey,
  drafts,
}: {
  workspaceKey: string;
  drafts: XDraft[];
}) {
  if (!drafts.length)
    return (
      <Empty title="No drafts yet">
        Reply to a post you like, or ask your agent: "Look at my X posts and
        draft three replies."{" "}
        <Link
          href={`/w/${workspaceKey}/agent`}
          className="font-medium text-primary hover:underline"
        >
          Connect an agent
        </Link>
      </Empty>
    );
  return drafts.map((draft) => (
    <DraftCard key={draft.id} workspaceKey={workspaceKey} draft={draft} />
  ));
}
