import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { fakeApi, item, show, workspace } from "../../../tests/data";
import { TodayPage } from "./TodayPage";

const today = (items = [item()]) => ({
  funnel: { found: 0, emails: 0, sent: 0, replied: 0, meetings: 0 },
  days: [],
  items,
  follow_ups: 0,
  ideas: 0,
  videos: 0,
  finding: false,
  reddit_posts: 0,
  x_posts: 0,
  to_approve: 0,
  leads: 0,
  waiting: items.length,
  sent_this_week: 0,
  replied_this_week: 0,
  footer: "",
});

const AUDIENCE = {
  id: 7,
  name: "Managers",
  problem: "",
  offer: "",
  role: "",
  not_fit: "",
  countries: [],
  size_min: null,
  size_max: null,
  for_work: true,
};

test("when we can't tell who buys it, it asks", async () => {
  const calls = fakeApi({
    "GET /workspaces/k1": workspace(),
    "GET /workspaces/k1/today": today([]),
  });
  show(<TodayPage workspaceKey="k1" />);
  await userEvent.type(await screen.findByLabelText("Your buyers"), "Agencies");
  await userEvent.click(screen.getByRole("button", { name: "Find people" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/audiences",
      body: { name: "Agencies" },
    }),
  );
});

test("while the website is read, it says so", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace({ reading: "reading", about: "" }),
  });
  show(<TodayPage workspaceKey="k1" />);
  expect(await screen.findByText("Reading tests4hire.com")).toBeInTheDocument();
});

test("without a readable website it asks three things", async () => {
  const calls = fakeApi({
    "GET /workspaces/k1": workspace({ reading: "ask" }),
  });
  show(<TodayPage workspaceKey="k1" />);
  await userEvent.type(
    await screen.findByLabelText("What do you sell?"),
    "Tests",
  );
  await userEvent.type(screen.getByLabelText("Who buys it?"), "Managers");
  await userEvent.click(screen.getByRole("button", { name: "Find people" }));
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: "POST /workspaces/k1/describe",
      body: { sells: "Tests", buyers: "Managers", where: "" },
    }),
  );
});

test("audiences can be removed or confirmed", async () => {
  const calls = fakeApi({
    "GET /workspaces/k1": workspace({ audiences: [AUDIENCE] }),
    "GET /workspaces/k1/today": today(),
  });
  show(<TodayPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Remove Managers" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "Looks right" }));
  await waitFor(() => {
    expect(calls.map((c) => c.route)).toContain(
      "DELETE /workspaces/k1/audiences/7",
    );
    expect(calls).toContainEqual({
      route: "PATCH /workspaces/k1",
      body: { audiences_confirmed: true },
    });
  });
});

test("nobody fitting is said plainly", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace({ audiences: [AUDIENCE] }),
    "GET /workspaces/k1/today": today([]),
  });
  show(<TodayPage workspaceKey="k1" />);
  expect(await screen.findByText("Nobody here yet")).toBeInTheDocument();
});

test("it says who is waiting, and sends them to Outreach", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace({ audiences: [AUDIENCE] }),
    "GET /workspaces/k1/today": {
      ...today([item(), item({ id: 2, name: "Bo Li", follow_up_due: true })]),
      follow_ups: 1,
      waiting: 1,
    },
  });
  show(<TodayPage workspaceKey="k1" />);
  expect(await screen.findByText("1 to write to")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Anna Ek/ })).toHaveAttribute(
    "href",
    "/w/k1/outreach?tab=waiting&person=1",
  );
  expect(screen.getByText("1 to follow up")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Bo Li/ })).toHaveAttribute(
    "href",
    "/w/k1/outreach?tab=follow_up&person=2",
  );
});
