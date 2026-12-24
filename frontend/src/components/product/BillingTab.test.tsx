import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { Plan, Report } from "@/lib/api";
import { fakeApi, show } from "../../../tests/data";
import { BillingTab } from "./BillingTab";

const plan: Plan = {
  paid: true,
  plan: "starter",
  next_plan: "",
  moving_up: false,
  available: true,
  on_sale: ["starter", "pro"],
  status: "active",
  next_billing_at: null,
  cancels: false,
};
const report: Report = {
  paid: true,
  used: 120,
  limit: 750,
  resets_on: "2027-01-01",
  kinds: [
    { kind: "x", used: 18 },
    { kind: "emails", used: 102 },
  ],
  earlier: [{ month: "2026-11-01", used: 431 }],
  prices: {
    email: 2,
    people: 2,
    check: 1,
    subreddit: 4,
    x_topic: 6,
    x_account: 12,
    youtube: 2,
  },
};

test("it shows what was used, on what, and where the invoices are", async () => {
  const calls = fakeApi({
    "GET /usage": report,
    "POST /workspaces/k1/plan/manage": new Error("Try again."),
  });
  show(<BillingTab workspaceKey="k1" plan={plan} />);
  expect(
    await screen.findByText("630 left. You get 750 new ones on January 1."),
  ).toBeVisible();
  expect(screen.getByRole("progressbar")).toHaveAttribute(
    "aria-valuenow",
    "120",
  );
  expect(screen.getByText("102")).toBeVisible();
  expect(screen.getByText("November 2026")).toBeVisible();
  expect(screen.getByText("431 credits")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "See invoices" }));
  expect(await screen.findByText("Try again.")).toBeVisible();
  expect(calls).toHaveLength(2);
});

test("the free plan sees what is left and how to get more", async () => {
  fakeApi({
    "GET /usage": {
      ...report,
      paid: false,
      used: 2,
      limit: 6,
      resets_on: null,
      earlier: [],
    },
  });
  show(<BillingTab workspaceKey="k1" plan={{ ...plan, status: "" }} />);
  expect(await screen.findByText(/4 left, for 2 credits/)).toBeVisible();
  expect(
    screen.getByRole("link", { name: "See the paid plans" }),
  ).toBeVisible();
  expect(screen.queryByText("What they went on")).not.toBeInTheDocument();
  expect(screen.queryByText("Invoices")).not.toBeInTheDocument();
});
