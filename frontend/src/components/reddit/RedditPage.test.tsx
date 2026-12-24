import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import type { Reddit, RedditPost } from "@/lib/api";
import { fakeApi, show, workspace } from "../../../tests/data";
import { ago } from "./PostRow";
import { RedditPage } from "./RedditPage";

let query = "";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  usePathname: () => "/w/k1/reddit",
  useSearchParams: () => new URLSearchParams(query),
}));
beforeEach(() => {
  query = "";
});

const post: RedditPost = {
  id: 7,
  subreddit: "hiring",
  title: "How do you test developers?",
  body: "We keep guessing.",
  url: "https://www.reddit.com/r/hiring/comments/a1/",
  score: 4,
  comments: 1,
  posted_at: "2026-12-23T00:00:00Z",
  why: "They ask how to test",
  mention: false,
  reply: "Ask for a small task",
  status: "waiting",
};
const PAGE = "GET /workspaces/k1/reddit";
const ONE = "POST /workspaces/k1/reddit/posts/7";
const page = (changes: Partial<Reddit> = {}): Reddit => ({
  month: null,
  looking: false,
  note: "",
  blocked: "",
  most_subreddits: 3,
  subreddits: [],
  posts: [],
  ...changes,
});

test("a new account starts with one button", async () => {
  const calls = fakeApi({
    [PAGE]: page(),
    "POST /workspaces/k1/reddit/search": page({ looking: true }),
  });
  show(<RedditPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find posts" }),
  );
  await waitFor(() =>
    expect(calls.map((c) => c.route)).toContain(
      "POST /workspaces/k1/reddit/search",
    ),
  );
});

test("on the paid plan it says how much of the month is used", async () => {
  fakeApi({ [PAGE]: page({ month: { used: 48, limit: 750 } }) });
  show(<RedditPage workspaceKey="k1" />);
  expect(
    await screen.findByText("48 of 750 credits used this month"),
  ).toBeInTheDocument();
});

test("the free plan sees what the paid one adds, under its posts", async () => {
  fakeApi({ [PAGE]: page({ posts: [post] }) });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText("Get new posts every day")).toBeVisible();
});

test("the paid plan isn't sold the paid plan", async () => {
  fakeApi({
    [PAGE]: page({ posts: [post], month: { used: 48, limit: 750 } }),
  });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText(/^Best posts for/)).toBeVisible();
  expect(screen.queryByText("Get new posts every day")).not.toBeInTheDocument();
});

test("while it looks, it says so", async () => {
  fakeApi({ [PAGE]: page({ looking: true }) });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText("Reading Reddit")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Looking" })).toBeDisabled();
});

test("when the free search is used, it says why there is no button", async () => {
  fakeApi({ [PAGE]: page({ blocked: "The free plan finds posts once." }) });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText(/finds posts once/)).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Find posts" }),
  ).not.toBeInTheDocument();
});

test("a changed reply is saved, copied and opened, then marked", async () => {
  const user = userEvent.setup();
  const open = vi.spyOn(window, "open").mockReturnValue(null);
  const calls = fakeApi({
    [PAGE]: page({
      posts: [post],
      subreddits: [{ id: 1, name: "hiring", rules: "No links", problem: "" }],
    }),
  });
  show(<RedditPage workspaceKey="k1" />);
  await user.type(await screen.findByLabelText("Your reply"), "!");
  expect(screen.getByText("No links")).toBeInTheDocument();
  await user.click(
    screen.getByRole("button", { name: "Copy reply and open Reddit" }),
  );
  expect(open).toHaveBeenCalledWith(post.url, "_blank", "noopener");
  expect(await navigator.clipboard.readText()).toBe("Ask for a small task!");
  await user.click(screen.getByRole("button", { name: "I posted it" }));
  await waitFor(() =>
    expect(calls).toContainEqual({ route: ONE, body: { status: "replied" } }),
  );
  expect(calls).toContainEqual({
    route: "PUT /workspaces/k1/reddit/posts/7/reply",
    body: { reply: "Ask for a small task!" },
  });
});

const second = {
  ...post,
  id: 8,
  title: "Second",
  body: "Is a test fair?",
  reply: "Two",
};
const honest = {
  ...post,
  id: 9,
  title: "Which tool tests developers?",
  mention: true,
  reply: "I make one",
};

test("posts where the product is an honest answer come first", async () => {
  fakeApi({
    [PAGE]: page({ posts: [post, second, honest], blocked: "Once only." }),
    "GET /workspaces/k1": { name: "Tests4Hire" },
  });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByLabelText("Your reply")).toHaveValue("I make one");
  expect(
    await screen.findByText("Asking for something like Tests4Hire"),
  ).toBeInTheDocument();
  expect(screen.getByText("More questions from your buyers")).toBeVisible();
  expect(
    screen
      .getAllByRole("button", { name: /r\/hiring/ })
      .map((a) => a.textContent),
  ).toEqual([
    expect.stringContaining("Which tool"),
    expect.stringContaining("How do you test"),
    expect.stringContaining("Second"),
  ]);
});

test("one kind of post needs no heading", async () => {
  fakeApi({ [PAGE]: page({ posts: [post] }) });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText(/^Best posts for/)).toBeVisible();
  expect(screen.queryByText(/More questions/)).not.toBeInTheDocument();
});

test("the button shows even when it can't be used, and says why", async () => {
  const calls = fakeApi({
    [PAGE]: page({ posts: [post], blocked: "Once only." }),
  });
  show(<RedditPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Find new posts" }),
  );
  expect(await screen.findByText("Once only.")).toBeInTheDocument();
  expect(calls.some((c) => c.route.endsWith("/search"))).toBe(false);
});

test("a post opens with its question and its reply", async () => {
  fakeApi({ [PAGE]: page({ posts: [post, second] }) });
  show(<RedditPage workspaceKey="k1" />);
  await userEvent.click(await screen.findByRole("button", { name: /Second/ }));
  expect(screen.getByText("Is a test fair?")).toBeInTheDocument();
  expect(screen.queryByText("We keep guessing.")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Your reply")).toHaveValue("Two");
  // Again closes it, and the first doesn't open instead.
  await userEvent.click(screen.getByRole("button", { name: /Second/ }));
  expect(screen.queryByLabelText("Your reply")).not.toBeInTheDocument();
});

test("without a reply, the post still opens", async () => {
  const open = vi.spyOn(window, "open").mockReturnValue(null);
  fakeApi({ [PAGE]: page({ posts: [{ ...post, reply: "" }] }) });
  show(<RedditPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Open on Reddit" }),
  );
  expect(open).toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "I posted it" })).toBeEnabled();
});

test("skipping is one click, opens the next, and can be undone", async () => {
  let posts = [post, second, honest];
  const calls = fakeApi({
    [PAGE]: () => page({ posts }),
    [ONE]: (body: { status: string }) => {
      posts =
        body.status === "skipped" ? [second, honest] : [post, second, honest];
      return post;
    },
  });
  show(<RedditPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: /How do you test/ }),
  );
  await userEvent.click(screen.getByRole("button", { name: "Skip" }));
  await waitFor(() =>
    expect(screen.getByLabelText("Your reply")).toHaveValue("Two"),
  );
  await userEvent.click(await screen.findByRole("button", { name: "Undo" }));
  expect(
    await screen.findByRole("button", { name: /How do you test/ }),
  ).toBeInTheDocument();
  expect(calls.filter((c) => c.route === ONE).map((c) => c.body)).toEqual([
    { status: "skipped" },
    { status: "waiting" },
  ]);
});

test("what they posted is kept", async () => {
  query = "tab=replied";
  fakeApi({ [PAGE]: page({ posts: [{ ...post, status: "replied" }] }) });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText("Ask for a small task")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: post.title })).toHaveAttribute(
    "href",
    post.url,
  );
});

test("the length and instructions for replies are saved together", async () => {
  query = "tab=style";
  const calls = fakeApi({
    [PAGE]: page(),
    "GET /workspaces/k1": workspace({ reply_instructions: "Be kind" }),
    "PATCH /workspaces/k1": workspace(),
  });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByRole("radio", { name: /Short/ })).toBeChecked();
  const example = screen.getByText(/^Pick one small thing/).textContent;
  await userEvent.click(screen.getByRole("radio", { name: /Detailed/ }));
  expect(screen.getByText(/^Pick one small thing/).textContent).not.toBe(
    example,
  );
  await userEvent.type(screen.getByLabelText("Your instructions"), "!");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "PATCH /workspaces/k1",
      body: { reply_length: "detailed", reply_instructions: "Be kind!" },
    }),
  );
});

test("a subreddit is added until the list is full", async () => {
  query = "tab=subreddits";
  const calls = fakeApi({ [PAGE]: page({ most_subreddits: 1 }) });
  const { unmount } = show(<RedditPage workspaceKey="k1" />);
  await userEvent.type(await screen.findByLabelText("Subreddit"), "r/SaaS");
  await userEvent.click(screen.getByRole("button", { name: "Add" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/reddit/subreddits",
      body: { subreddit: "r/SaaS" },
    }),
  );
  unmount();
  fakeApi({
    [PAGE]: page({
      most_subreddits: 1,
      subreddits: [{ id: 1, name: "SaaS", rules: "", problem: "" }],
    }),
  });
  show(<RedditPage workspaceKey="k1" />);
  expect(await screen.findByText("r/SaaS")).toBeInTheDocument();
  expect(screen.queryByLabelText("Subreddit")).not.toBeInTheDocument();
});

test("how long ago", () => {
  const now = new Date("2026-12-23T12:00:00Z").getTime();
  expect(ago("2026-12-23T11:30:00Z", now)).toBe("just now");
  expect(ago("2026-12-23T07:00:00Z", now)).toBe("5h ago");
  expect(ago("2026-12-21T07:00:00Z", now)).toBe("2d ago");
});
