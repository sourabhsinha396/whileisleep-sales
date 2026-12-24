import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import type { Idea, Video, YouTube } from "@/lib/api";
import { fakeApi, show } from "../../../tests/data";
import { YouTubePage } from "./YouTubePage";

let query = "";
const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/w/k1/youtube",
  useSearchParams: () => new URLSearchParams(query),
}));
beforeEach(() => {
  query = "";
});

const video: Video = {
  id: 5,
  title: "Interviews lie",
  url: "https://www.youtube.com/watch?v=a",
  thumbnail_url: "",
  channel: "Hiring Talks",
  channel_id: 3,
  topic_id: 1,
  is_short: false,
  published_at: "2026-11-01T00:00:00Z",
  views: 124000,
  usual_views: 10000,
  times_usual: 12.4,
  why: "",
};
const idea: Idea = {
  id: 9,
  title: "What an interview misses",
  hook: "Show a bad hire",
  outline: "",
  why: "",
  status: "waiting",
  link: "",
  videos: [video],
};
const TOPIC = { id: 1, text: "hiring", problem: "", outliers: 1 };
const PAGE = "GET /workspaces/k1/youtube";
const page = (changes: Partial<YouTube> = {}): YouTube => ({
  month: null,
  paid: true,
  finding: false,
  refreshing: false,
  note: "",
  suggested_topics: [],
  topics: [],
  channels: [],
  videos: [],
  ideas: [],
  ...changes,
});

test("the free plan is told how to find more, and nothing else", async () => {
  fakeApi({ [PAGE]: page({ paid: false }) });
  show(<YouTubePage workspaceKey="k1" />);
  expect(await screen.findByText("See plans from $19")).toBeInTheDocument();
  expect(screen.queryByLabelText("Topic")).not.toBeInTheDocument();
});

test("the paid plan starts from topics that fit the product", async () => {
  const calls = fakeApi({
    [PAGE]: page({ suggested_topics: ["how to hire"] }),
    "POST /workspaces/k1/youtube/topics": { id: 1, outliers: 2 },
  });
  show(<YouTubePage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "how to hire" }),
  );
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/youtube/topics",
      body: { topic: "how to hire" },
    }),
  );
  expect(
    await screen.findByText('2 outliers for "how to hire"'),
  ).toBeInTheDocument();
});

test("an outlier says how far above usual it is, and becomes an idea", async () => {
  const calls = fakeApi({ [PAGE]: page({ topics: [TOPIC], videos: [video] }) });
  show(<YouTubePage workspaceKey="k1" />);
  expect(await screen.findByText("12×")).toBeInTheDocument();
  expect(screen.getByText("124K views, usually 10K")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Use it" }));
  await userEvent.type(screen.getByLabelText("Title of your video"), "Mine");
  await userEvent.click(screen.getByRole("button", { name: "Save idea" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/youtube/ideas",
      body: { title: "Mine", hook: "", videos: [5] },
    }),
  );
});

test("an idea is skipped with a reason, and that can be undone", async () => {
  query = "tab=ideas";
  const calls = fakeApi({ [PAGE]: page({ ideas: [idea] }) });
  show(<YouTubePage workspaceKey="k1" />);
  await userEvent.click(await screen.findByRole("button", { name: "Skip" }));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "Weak idea" }),
  );
  await userEvent.click(await screen.findByRole("button", { name: "Undo" }));
  const route = "POST /workspaces/k1/youtube/ideas/9";
  await waitFor(() =>
    expect(calls.filter((c) => c.route === route).map((c) => c.body)).toEqual([
      { status: "skipped", reason: "bad_draft" },
      { status: "waiting", link: "" },
    ]),
  );
});

test("a made video keeps its link", async () => {
  query = "tab=ideas";
  const calls = fakeApi({
    [PAGE]: page({ ideas: [{ ...idea, status: "making" }] }),
  });
  show(<YouTubePage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "I made it" }),
  );
  await userEvent.type(screen.getByLabelText(/Link/), "https://youtu.be/x");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/youtube/ideas/9",
      body: { status: "made", link: "https://youtu.be/x" },
    }),
  );
});

test("outliers can be filtered and sorted", async () => {
  const days = (n: number) =>
    new Date(Date.now() - n * 86_400_000).toISOString();
  const old = { ...video, title: "Old", published_at: days(200) };
  const short = {
    ...video,
    id: 6,
    title: "Clip",
    is_short: true,
    views: 900000,
    times_usual: 4,
    topic_id: 2,
    published_at: days(5),
  };
  fakeApi({
    [PAGE]: page({
      topics: [TOPIC, { ...TOPIC, id: 2, text: "salaries" }],
      videos: [old, short],
    }),
  });
  show(<YouTubePage workspaceKey="k1" />);
  const titles = () =>
    screen.queryAllByRole("article").map((card) => card.textContent);
  const choose = async (menu: RegExp, option: string) => {
    await userEvent.click(screen.getByRole("button", { name: menu }));
    await userEvent.click(
      await screen.findByRole("menuitem", { name: option }),
    );
  };
  await screen.findByText("Old");
  expect(titles()[0]).toContain("Old");
  await choose(/^Sort by/, "Most views");
  expect(titles()[0]).toContain("Clip");

  await choose(/^Found through/, "hiring");
  expect(titles()).toHaveLength(1);
  expect(titles()[0]).toContain("Old");
  await userEvent.click(screen.getByRole("button", { name: "Shorts" }));
  await userEvent.click(screen.getByRole("button", { name: "Show all 2" }));
  expect(titles()).toHaveLength(2);

  await choose(/^Published/, "Last 30 days");
  expect(titles()).toHaveLength(1);
  expect(titles()[0]).toContain("Clip");
});

test("a new account sees videos on the free plan, each with why it's there", async () => {
  const picked = { ...video, why: "It names the fear" };
  fakeApi({
    [PAGE]: page({ paid: false, topics: [TOPIC], videos: [picked] }),
  });
  show(<YouTubePage workspaceKey="k1" />);
  expect(await screen.findByText("It names the fear")).toBeInTheDocument();
  expect(screen.getByText(/^YouTube outliers for/)).toBeInTheDocument();
  expect(screen.getByText("Find new outliers every day")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Use it" }));
  expect(screen.getByLabelText("Title of your video")).toHaveValue("");
});

test("while its first videos are found, it says so", async () => {
  fakeApi({ [PAGE]: page({ paid: false, finding: true }) });
  show(<YouTubePage workspaceKey="k1" />);
  expect(await screen.findByText("Finding videos for you")).toBeInTheDocument();
});

test("a click finds new videos, and says how many", async () => {
  let looks = 0;
  const calls = fakeApi({
    // Looking on the first read after the click, done on the next.
    [PAGE]: () => {
      const clicked = calls.some((c) => c.route.endsWith("/refresh"));
      if (clicked) looks += 1;
      return page({
        topics: [TOPIC],
        refreshing: looks === 1,
        videos:
          looks > 1 ? [video, { ...video, id: 6, title: "New" }] : [video],
      });
    },
    "POST /workspaces/k1/youtube/refresh": { ok: true },
  });
  show(<YouTubePage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find new videos" }),
  );
  expect(await screen.findByRole("button", { name: "Looking" })).toBeDisabled();
  expect(
    await screen.findByText("1 new video", {}, { timeout: 4000 }),
  ).toBeInTheDocument();
  expect(screen.getByText("New")).toBeInTheDocument();
});

test("on the free plan, finding more leads to the paid one", async () => {
  const calls = fakeApi({
    [PAGE]: page({ paid: false, topics: [TOPIC], videos: [video] }),
  });
  show(<YouTubePage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find new videos" }),
  );
  expect(replace).toHaveBeenCalledWith(
    expect.stringContaining("tab=searches"),
    expect.anything(),
  );
  expect(calls.some((c) => c.route.endsWith("/refresh"))).toBe(false);
});
