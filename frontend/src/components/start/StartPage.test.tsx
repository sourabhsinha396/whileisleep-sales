import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import type { Step } from "@/lib/api";
import { fakeApi, item, show, workspace } from "../../../tests/data";
import { StartPage } from "./StartPage";
import { StartRow } from "./StartRow";

vi.mock("next/navigation", () => ({ usePathname: () => "/w/k1/today" }));

const steps = (...done: string[]): Step[] =>
  ["buyers", "agent", "email", "reply", "address"].map((key) => ({
    key,
    optional: key === "address",
    seen: key === "buyers",
    done: done.includes(key),
  }));
const buyers = {
  id: 1,
  name: "Agencies",
  problem: "",
  offer: "",
  role: "",
  not_fit: "",
  countries: [],
  size_min: null,
  size_max: null,
  for_work: true,
};
const api = (list: Step[], changes: object = {}, more: object = {}) =>
  fakeApi({
    "GET /workspaces/k1": workspace({ audiences: [buyers], ...changes }),
    "GET /workspaces/k1/steps": list,
    "GET /connections": [],
    "GET /workspaces/k1/today": {
      items: [],
      videos: 12,
      reddit_posts: 1,
      x_posts: 0,
      leads: 0,
      finding: false,
    },
    ...more,
  });

test("the first step is answered on the page", async () => {
  const calls = api(steps(), {}, { "PATCH /workspaces/k1": workspace() });
  show(<StartPage workspaceKey="k1" />);
  expect(await screen.findByText("0 of 4 done")).toBeVisible();
  expect(screen.getByText("Agencies")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Looks right" }));
  expect(calls.find((c) => c.route.startsWith("PATCH"))?.body).toEqual({
    audiences_confirmed: true,
  });
});

test("only the next step is open, and another can be opened instead", async () => {
  api(steps("buyers", "agent"));
  show(<StartPage workspaceKey="k1" />);
  expect(
    await screen.findByRole("link", { name: "Add a company" }),
  ).toHaveAttribute("href", "/w/k1/today");
  await userEvent.click(
    screen.getByRole("button", { name: "Reply to a post on Reddit or X" }),
  );
  expect(screen.getByRole("link", { name: "See Reddit posts" })).toBeVisible();
  expect(screen.queryByText("Add a company")).not.toBeInTheDocument();
});

test("a step can be ticked by hand, and only that one undone", async () => {
  const calls = api(steps("buyers", "agent", "email"));
  show(<StartPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Mark as done" }),
  );
  // We saw the first one ourselves.
  await userEvent.click(screen.getAllByRole("button", { name: "Undo" })[1]);
  const ticks = calls.filter((c) => c.route.startsWith("PUT"));
  expect(ticks).toEqual([
    { route: "PUT /workspaces/k1/steps/reply", body: { done: true } },
    { route: "PUT /workspaces/k1/steps/email", body: { done: false } },
  ]);
});

test("it shows what is already there, and leaves the address for later", async () => {
  api(steps());
  show(<StartPage workspaceKey="k1" />);
  expect(await screen.findByRole("link", { name: "12 videos" })).toBeVisible();
  expect(screen.getByRole("link", { name: "1 Reddit post" })).toBeVisible();
  expect(
    screen.queryByRole("link", { name: /X post/ }),
  ).not.toBeInTheDocument();
  expect(screen.queryByText("Your postal address")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /Optional/ }));
  expect(screen.getByText("Your postal address")).toBeVisible();
});

test("a new workspace first waits for its website", async () => {
  api(steps(), { reading: "reading" });
  show(<StartPage workspaceKey="k1" />);
  expect(await screen.findByText("Reading tests4hire.com")).toBeVisible();
});

test("the menu shows the next step until all are done", async () => {
  api(steps("buyers"));
  const { unmount } = show(<StartRow workspaceKey="k1" />);
  expect(await screen.findByRole("link")).toHaveTextContent(
    "Get started1 of 4Put your Claude or ChatGPT on it",
  );
  unmount();
  const calls = api(steps("buyers", "email", "reply", "agent"));
  show(<StartRow workspaceKey="k1" />);
  await vi.waitFor(() => expect(calls).toHaveLength(1));
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

test("opening the people we picked completes that step", async () => {
  const today = {
    items: [item()],
    videos: 0,
    reddit_posts: 0,
    x_posts: 0,
    leads: 0,
    finding: false,
  };
  const calls = api(
    steps("buyers", "agent"),
    {},
    { "GET /workspaces/k1/today": today },
  );
  show(<StartPage workspaceKey="k1" />);
  expect(
    await screen.findByRole("link", { name: "See who we picked" }),
  ).toBeVisible();
  expect(await screen.findByRole("link", { name: "1 person" })).toBeVisible();
  await userEvent.click(
    screen.getByRole("link", { name: "See who we picked" }),
  );
  await vi.waitFor(() =>
    expect(calls).toContainEqual({
      route: "PUT /workspaces/k1/steps/email",
      body: { done: true },
    }),
  );
});

test("an agent is connected right on the page, or later", async () => {
  const calls = api(steps("buyers"));
  show(<StartPage workspaceKey="k1" />);
  await userEvent.click(await screen.findByLabelText("Codex"));
  expect(
    screen.getByText(
      /customers for Tests4Hire \(tests4hire.com\). Read .*\/llms.txt first/,
    ),
  ).toHaveTextContent(/every weekday at 10 AM.*find 10 new companies/);
  expect(screen.getByText("Waiting for it to sign in")).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", { name: "I'll do this later" }),
  );
  expect(calls).toContainEqual({
    route: "PUT /workspaces/k1/steps/agent",
    body: { done: true },
  });
});
