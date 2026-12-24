"use client";

import {
  Clapperboard,
  Lightbulb,
  RefreshCw,
  Search,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { Empty } from "@/components/outreach/TodayPage";
import { MonthUse } from "@/components/shell/MonthUse";
import { PageHeader } from "@/components/shell/PageHeader";
import { PaidNudge } from "@/components/shell/PaidNudge";
import { SideTabs } from "@/components/shell/SideTabs";
import { useSayNew } from "@/components/shell/useSayNew";
import { useTab } from "@/components/shell/useTab";
import {
  Filters,
  pick,
  START,
  type View,
  withKnownSource,
} from "@/components/youtube/Filters";
import { IdeaCard } from "@/components/youtube/IdeaCard";
import { Searches } from "@/components/youtube/Searches";
import { VideoCard } from "@/components/youtube/VideoCard";
import { call, type Idea, type YouTube } from "@/lib/api";
import { AT_MOST, VIDEOS_PER_TOPIC } from "@/lib/plan";
import { useChange, useWorkspace, useYouTube } from "@/lib/query";

const TABS = ["outliers", "ideas", "made", "searches"] as const;

const ABOUT = {
  outliers: "At least 3 times their channel's usual views. Learn what worked.",
  ideas: "Videos you could make for your product",
  made: undefined,
  searches: "What we look at to find your videos",
};

export function YouTubePage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  // Kept here, so it survives a look at the other tabs.
  const [view, setView] = useState<View>(START);
  const { data } = useYouTube(workspaceKey);
  const product = useWorkspace(workspaceKey).data?.name ?? "your product";
  const made = data?.ideas.filter((idea) => idea.status === "made");
  const ideas = data?.ideas.filter((idea) => idea.status !== "made");
  const titles = {
    outliers: "Outliers",
    ideas: "Ideas",
    made: "Made",
    searches: "Topics and channels",
  };
  return (
    <SideTabs
      title="YouTube"
      value={tab}
      onValueChange={setTab}
      tabs={[
        {
          value: "outliers",
          label: titles.outliers,
          icon: TrendingUp,
          count: data?.videos.length,
        },
        {
          value: "ideas",
          label: titles.ideas,
          icon: Lightbulb,
          count: ideas?.length,
        },
        {
          value: "made",
          label: titles.made,
          icon: Clapperboard,
          count: made?.length,
        },
        {
          value: "searches",
          label: "Searches",
          icon: Search,
          count: data ? data.topics.length + data.channels.length : undefined,
        },
      ]}
    >
      <PageHeader
        title={
          tab === "outliers" ? `YouTube outliers for ${product}` : titles[tab]
        }
        description={ABOUT[tab]}
      >
        {data && (tab === "outliers" || tab === "searches") ? (
          <MonthUse month={data.month} />
        ) : null}
        {tab === "outliers" &&
        data &&
        !data.finding &&
        (data.topics.length || data.channels.length) ? (
          <FindNew
            workspaceKey={workspaceKey}
            data={data}
            onNotPaid={() => setTab("searches")}
          />
        ) : null}
      </PageHeader>
      {data ? (
        tab === "searches" ? (
          <Page>
            <Setup workspaceKey={workspaceKey} data={data} />
          </Page>
        ) : tab === "outliers" ? (
          <Outliers
            workspaceKey={workspaceKey}
            data={data}
            view={view}
            onView={setView}
          />
        ) : (
          <Ideas
            workspaceKey={workspaceKey}
            ideas={(tab === "made" ? made : ideas) ?? []}
            empty={
              tab === "made" ? (
                <Empty title="Nothing made yet">
                  Mark an idea as made and it shows here, with its link.
                </Empty>
              ) : (
                <Empty title="No ideas yet">
                  Pick a video under Outliers, or ask your agent: "Look at my
                  outlier videos and save three ideas."{" "}
                  <Link
                    href={`/w/${workspaceKey}/agent`}
                    className="font-medium text-primary hover:underline"
                  >
                    Connect an agent
                  </Link>
                </Empty>
              )
            }
          />
        )
      ) : null}
    </SideTabs>
  );
}

function FindNew({
  workspaceKey,
  data,
  onNotPaid,
}: {
  workspaceKey: string;
  data: YouTube;
  onNotPaid: () => void;
}) {
  const start = useChange(workspaceKey, () =>
    call("POST", `/workspaces/${workspaceKey}/youtube/refresh`),
  );
  const busy = start.isPending || data.refreshing;
  const sayNew = useSayNew({
    busy,
    items: data.videos,
    note: data.note,
    one: "video",
    nothing: "Nothing new this time. Try another topic under Searches.",
  });
  return (
    <button
      type="button"
      disabled={busy}
      onClick={() => {
        if (!data.paid) {
          onNotPaid();
          return;
        }
        start.mutate(undefined, {
          onSuccess: sayNew,
          onError: (error) => toast(error.message),
        });
      }}
      className="btn btn-plain"
    >
      <RefreshCw className={busy ? "animate-spin" : ""} aria-hidden="true" />
      {busy ? "Looking" : "Find new videos"}
    </button>
  );
}

function Page({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex w-full max-w-3xl flex-col gap-4 p-4 md:p-6">
      {children}
    </div>
  );
}

/** What to look for, and on the free plan, how to look for more. */
function Setup({
  workspaceKey,
  data,
}: {
  workspaceKey: string;
  data: YouTube;
}) {
  return (
    <>
      {data.paid ? null : <Upgrade workspaceKey={workspaceKey} />}
      {data.paid || data.topics.length || data.channels.length ? (
        <Searches workspaceKey={workspaceKey} data={data} />
      ) : null}
    </>
  );
}

function Upgrade({ workspaceKey }: { workspaceKey: string }) {
  const product = useWorkspace(workspaceKey).data?.name ?? "your product";
  return (
    <PaidNudge workspaceKey={workspaceKey} title="Find new outliers every day">
      We check up to {(AT_MOST.topics * VIDEOS_PER_TOPIC).toLocaleString("en")}{" "}
      videos a month for {product}, on the topics and channels you choose.
    </PaidNudge>
  );
}

function Outliers({
  workspaceKey,
  data,
  view,
  onView,
}: {
  workspaceKey: string;
  data: YouTube;
  view: View;
  onView: (view: View) => void;
}) {
  if (data.finding)
    return (
      <Empty title="Finding videos for you">
        We search for what your buyers watch, and keep the videos worth learning
        from. This takes about a minute.
      </Empty>
    );
  if (!data.topics.length && !data.channels.length)
    return (
      <Page>
        <Setup workspaceKey={workspaceKey} data={data} />
      </Page>
    );
  if (!data.videos.length)
    return (
      <Empty title="Nothing stands out yet">
        None of the videos we found got 3 times their channel's usual views. Try
        another topic, in words your buyers would use.{" "}
        <Link
          href={`/w/${workspaceKey}/youtube?tab=searches`}
          className="font-medium text-primary hover:underline"
        >
          Add a topic
        </Link>
      </Empty>
    );
  const videos = pick(data.videos, withKnownSource(view, data));
  return (
    <>
      <Filters
        data={data}
        view={withKnownSource(view, data)}
        onChange={onView}
      />
      {videos.length ? (
        <ul className="grid gap-x-4 gap-y-6 p-4 @xl:grid-cols-2 @4xl:grid-cols-3 md:p-6">
          {videos.map((video) => (
            <li key={video.id}>
              <VideoCard workspaceKey={workspaceKey} video={video} />
            </li>
          ))}
        </ul>
      ) : (
        <Empty title="Nothing matches">
          <button
            type="button"
            onClick={() => onView({ ...START, sort: view.sort })}
            className="font-medium text-primary hover:underline"
          >
            Show all {data.videos.length}
          </button>
        </Empty>
      )}
      {data.paid ? null : (
        <div className="px-4 pb-6 md:px-6">
          <Upgrade workspaceKey={workspaceKey} />
        </div>
      )}
    </>
  );
}

function Ideas({
  workspaceKey,
  ideas,
  empty,
}: {
  workspaceKey: string;
  ideas: Idea[];
  empty: React.ReactNode;
}) {
  if (!ideas.length) return <>{empty}</>;
  return (
    <Page>
      {ideas.map((idea) => (
        <IdeaCard key={idea.id} workspaceKey={workspaceKey} idea={idea} />
      ))}
    </Page>
  );
}
