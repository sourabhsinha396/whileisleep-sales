import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import type { XPage as Data, XDraft, XPost } from "@/lib/api";
import { fakeApi, show } from "../../../tests/data";
import { composer } from "./DraftCard";
import { XPage } from "./XPage";

let query = "";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  usePathname: () => "/w/k1/x",
  useSearchParams: () => new URLSearchParams(query),
}));
beforeEach(() => {
  query = "";
});

const post: XPost = {
  id: 5,
  url: "https://x.com/teaman/status/1",
  text: "Tea first",
  handle: "teaman",
  author: "Tea Man",
  avatar_url: "",
  followers: 900,
  published_at: new Date().toISOString(),
  views: 9000,
  likes: 12,
  replies: 3,
  usual_views: 1000,
  times_usual: 9,
};
const draft: XDraft = {
  id: 3,
  is_reply: true,
  text: "Milk & tea",
  status: "waiting",
  source_id: "1",
  source_handle: "teaman",
  post,
};
const TOPIC = {
  id: 1,
  kind: "topic" as const,
  text: "tea",
  author: "",
  problem: "",
  found: 1,
};
const PAGE = "GET /workspaces/k1/x";
const page = (changes: Partial<Data> = {}): Data => ({
  month: null,
  looking: false,
  note: "",
  blocked: "",
  searches: [],
  posts: [],
  drafts: [],
  ...changes,
});

test("without posts it starts with one button, never a key", async () => {
  const calls = fakeApi({
    [PAGE]: page(),
    "POST /workspaces/k1/x/look": { ok: true },
  });
  show(<XPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find posts" }),
  );
  expect(calls.some((c) => c.route.endsWith("/look"))).toBe(true);
  expect(screen.queryByText(/key|token|\$/i)).not.toBeInTheDocument();
});

test("while the first posts are found, it says so", async () => {
  fakeApi({ [PAGE]: page({ looking: true }) });
  show(<XPage workspaceKey="k1" />);
  expect(await screen.findByText("Finding posts for you")).toBeInTheDocument();
});

test("a topic is searched and what it found is said", async () => {
  query = "tab=searches";
  const calls = fakeApi({
    [PAGE]: page(),
    "POST /workspaces/k1/x/topics": { id: 1, found: 4 },
  });
  show(<XPage workspaceKey="k1" />);
  await userEvent.type(await screen.findByLabelText("Topic"), "loose tea");
  await userEvent.click(screen.getAllByRole("button", { name: "Look" })[0]);
  expect(await screen.findByText("4 posts from loose tea")).toBeInTheDocument();
  expect(calls).toContainEqual({
    route: "POST /workspaces/k1/x/topics",
    body: { topic: "loose tea" },
  });
});

test("the button says when they can't look again, and doesn't look", async () => {
  const calls = fakeApi({
    [PAGE]: page({ searches: [TOPIC], posts: [post], blocked: "Once only." }),
  });
  show(<XPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find new posts" }),
  );
  expect(await screen.findByText("Once only.")).toBeInTheDocument();
  expect(calls.some((c) => c.route.endsWith("/look"))).toBe(false);
});

test("looking again says when there is nothing new", async () => {
  fakeApi({
    [PAGE]: page({ searches: [TOPIC], posts: [post] }),
    "POST /workspaces/k1/x/look": { ok: true },
  });
  show(<XPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find new posts" }),
  );
  expect(await screen.findByText(/Nothing new/)).toBeInTheDocument();
});

test("a post shows how far above usual it is, and becomes a reply", async () => {
  const calls = fakeApi({
    [PAGE]: page({ searches: [TOPIC], posts: [post] }),
    "POST /workspaces/k1/x/drafts": draft,
  });
  show(<XPage workspaceKey="k1" />);
  expect(await screen.findByText("9.0×")).toBeInTheDocument();
  expect(screen.getByText("9K views").parentElement).toHaveTextContent(
    "9K views, usually 1K · 12 likes · 3 replies",
  );
  await userEvent.click(screen.getByRole("button", { name: "Reply" }));
  await userEvent.type(screen.getByLabelText("Your reply"), "Milk first");
  await userEvent.click(screen.getByRole("button", { name: "Save draft" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/x/drafts",
      body: { text: "Milk first", post: 5, is_reply: true },
    }),
  );
});

test("a draft is changed, opened in X and removed", async () => {
  query = "tab=drafts";
  const calls = fakeApi({
    [PAGE]: page({ drafts: [draft] }),
    "POST /workspaces/k1/x/drafts/3": draft,
  });
  show(<XPage workspaceKey="k1" />);
  const box = await screen.findByLabelText("Your reply");
  await userEvent.type(box, "!");
  expect(screen.getByText("269 left")).toBeInTheDocument();
  const link = screen.getByRole("link", { name: "Reply on X" });
  expect(link).toHaveAttribute("href", composer(draft, "Milk & tea!"));
  await userEvent.click(link);
  await userEvent.click(screen.getByRole("button", { name: "Remove" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/x/drafts/3",
      body: { status: "removed" },
    }),
  );
});

test("a draft shows the post it answers, or says that it's gone", async () => {
  query = "tab=drafts";
  fakeApi({
    [PAGE]: page({ drafts: [draft, { ...draft, id: 4, post: null }] }),
  });
  show(<XPage workspaceKey="k1" />);
  expect(await screen.findByText("Tea first")).toBeInTheDocument();
  expect(screen.getByText("Tea Man")).toBeInTheDocument();
  expect(screen.getByText(/only on X now/)).toBeInTheDocument();
  for (const link of screen.getAllByRole("link", { name: "View on X" }))
    expect(link).toHaveAttribute("href", "https://x.com/teaman/status/1");
});

test("a reply opens under the post it answers", () => {
  const link = new URL(composer(draft, "Milk & tea"));
  expect(link.searchParams.get("text")).toBe("Milk & tea");
  expect(link.searchParams.get("in_reply_to")).toBe("1");
  expect(composer({ ...draft, is_reply: false }, "Hi")).not.toContain("reply");
});

test("a long post is cut short, and links say where they go", async () => {
  const text = `Read https://www.tea.com/how-to?a=1 ${"and more ".repeat(40)}`;
  fakeApi({
    [PAGE]: page({
      searches: [TOPIC],
      posts: [
        { ...post, text },
        { ...post, id: 6 },
      ],
    }),
  });
  show(<XPage workspaceKey="k1" />);
  expect(await screen.findByRole("link", { name: "tea.com" })).toHaveAttribute(
    "href",
    "https://www.tea.com/how-to?a=1",
  );
  expect(screen.getAllByText(/12 likes · 3 replies/)).toHaveLength(2);
  // Only the long one has more to show.
  await userEvent.click(screen.getByRole("button", { name: "Show more" }));
  expect(screen.getByRole("button", { name: "Show less" })).toBeVisible();
});
