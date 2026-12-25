import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import type { Plan } from "@/lib/api";
import { useMe } from "@/lib/query";
import { fakeApi, show } from "../../../tests/data";
import { PaidPage } from "./PaidPage";
import { PlanCard } from "./PlanCard";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const plan = (changes: Partial<Plan> = {}): Plan => ({
  paid: false,
  available: true,
  status: "",
  next_billing_at: null,
  cancels: false,
  ...changes,
});
const PAID = { paid: true, next_billing_at: "2027-01-24T10:00:00Z" };

afterEach(() => {
  vi.useRealTimers();
});

test("Upgrade asks the server for a payment page", async () => {
  const calls = fakeApi({
    "POST /workspaces/k1/plan/checkout": new Error("Try again in a minute."),
  });
  show(<PlanCard workspaceKey="k1" plan={plan()} />);
  expect(screen.queryByText("Past invoices")).not.toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "Get the paid plan" }),
  );
  expect(await screen.findByText("Try again in a minute.")).toBeInTheDocument();
  expect(calls).toHaveLength(1);
});

test.each([
  [{ ...PAID, status: "active" }, "Renews on January 24, 2027."],
  [
    { ...PAID, status: "active", cancels: true },
    "Cancelled. You keep it until January 24, 2027.",
  ],
  [{ status: "on_hold" }, /Your last payment didn't go through/],
])("the plan says where it stands", (changes, text) => {
  show(<PlanCard workspaceKey="k1" plan={plan(changes)} />);
  expect(screen.getByText(text)).toBeInTheDocument();
  expect(screen.queryByText("Get the paid plan")).not.toBeInTheDocument();
});

test("the plan says the most it can bring", () => {
  show(<PlanCard workspaceKey="k1" plan={plan()} />);
  const paid = within(screen.getByRole("region", { name: "Paid plan" }));
  expect(paid.getByText("250")).toBeInTheDocument();
  expect(paid.getByText("750 credits a month, for up to")).toBeInTheDocument();
  expect(paid.getByRole("button", { name: "Get the paid plan" })).toBeEnabled();
});

test("someone set to paid by hand has nothing to buy", () => {
  show(<PlanCard workspaceKey="k1" plan={plan({ paid: true })} />);
  expect(screen.getByText("Your plan")).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("without a payment service nothing can be bought", () => {
  show(<PlanCard workspaceKey="k1" plan={plan({ available: false })} />);
  expect(
    screen.getByText("The paid plan isn't on sale yet."),
  ).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("after paying it asks until the payment is there", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let asked = 0;
  const calls = fakeApi({
    "POST /plan/refresh": () => {
      asked += 1;
      return plan(asked > 1 ? { ...PAID, status: "active" } : {});
    },
  });
  show(<PaidPage workspaceKey="k1" />);
  expect(await screen.findByText("Checking your payment")).toBeInTheDocument();
  await vi.advanceTimersByTimeAsync(3500);
  expect(
    await screen.findByText("You're on the paid plan"),
  ).toBeInTheDocument();
  await vi.advanceTimersByTimeAsync(10_000);
  expect(calls).toHaveLength(2);
});

const Both = () => {
  const me = useMe();
  return me.data ? <PaidPage workspaceKey="k1" /> : null;
};

test("the sidebar learns about a new plan", async () => {
  const calls = fakeApi({
    "GET /me": { paid: false },
    "POST /plan/refresh": plan({ ...PAID }),
  });
  show(<Both />);
  expect(
    await screen.findByText("You're on the paid plan"),
  ).toBeInTheDocument();
  await vi.waitFor(() =>
    expect(
      calls.filter(({ route }) => route === "GET /me").length,
    ).toBeGreaterThan(1),
  );
});

test("a payment that isn't there after two minutes isn't promised", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  fakeApi({ "POST /plan/refresh": plan() });
  show(<PaidPage workspaceKey="k1" />);
  await vi.advanceTimersByTimeAsync(130_000);
  expect(
    await screen.findByText("We don't see your payment yet"),
  ).toBeInTheDocument();
});
