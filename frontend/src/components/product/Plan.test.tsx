import { screen, waitFor, within } from "@testing-library/react";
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
  plan: "starter",
  next_plan: "",
  moving_up: false,
  available: true,
  on_sale: ["starter", "pro"],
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
  await userEvent.click(screen.getByRole("button", { name: "Get Starter" }));
  expect(await screen.findByText("Try again in a minute.")).toBeInTheDocument();
  expect(calls[0].body).toEqual({ plan: "starter" });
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
  expect(screen.queryByText("Get Starter")).not.toBeInTheDocument();
});

test("both plans say the most they can bring", () => {
  show(<PlanCard workspaceKey="k1" plan={plan()} />);
  const starter = within(screen.getByRole("region", { name: "Starter" }));
  const pro = within(screen.getByRole("region", { name: "Pro" }));
  expect(starter.getByText("250")).toBeInTheDocument();
  expect(pro.getByText("5,000 credits a month, for up to")).toBeInTheDocument();
  expect(pro.getByText(/3D video for every day/)).toBeInTheDocument();
  expect(pro.getByRole("button", { name: "Get Pro" })).toBeEnabled();
});

test("moving up says what it costs first, then waits for the payment", async () => {
  const active = plan({ ...PAID, status: "active" });
  const calls = fakeApi({
    "POST /plan/cost": { cents: 8950, currency: "USD" },
    "POST /plan/change": active,
  });
  show(<PlanCard workspaceKey="k1" plan={active} />);
  await userEvent.click(screen.getByRole("button", { name: "Move up to Pro" }));
  expect(await screen.findByText(/We charge \$89\.50/)).toBeInTheDocument();
  expect(calls.map((c) => c.route)).toEqual(["POST /plan/cost"]);
  await userEvent.click(
    screen.getByRole("button", { name: "Pay and move up" }),
  );
  await waitFor(() => expect(push).toHaveBeenCalledWith("/w/k1/paid?plan=pro"));
  expect(calls[1].body).toEqual({ plan: "pro" });
});

test("a move down waits for the next payment and can be taken back", async () => {
  const pro = plan({ ...PAID, plan: "pro", status: "active" });
  const calls = fakeApi({ "POST /plan/change": pro });
  show(<PlanCard workspaceKey="k1" plan={{ ...pro, next_plan: "starter" }} />);
  expect(screen.getByText("Starts on January 24, 2027")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Stay on Pro" }));
  expect(await screen.findByText("You stay on Pro")).toBeInTheDocument();
  expect(calls[0].body).toEqual({ plan: "pro" });
});

test("while the payment for Pro is on its way, it can't be bought twice", () => {
  const active = plan({ ...PAID, status: "active", moving_up: true });
  show(<PlanCard workspaceKey="k1" plan={active} />);
  expect(screen.getByText(/Your payment is on its way/)).toBeInTheDocument();
  expect(screen.queryByText("Move up to Pro")).not.toBeInTheDocument();
});

test("someone set to paid by hand has nothing to buy", () => {
  show(<PlanCard workspaceKey="k1" plan={plan({ paid: true })} />);
  expect(screen.getByText("Your plan")).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("without a payment service nothing can be bought", () => {
  show(
    <PlanCard
      workspaceKey="k1"
      plan={plan({ available: false, on_sale: [] })}
    />,
  );
  expect(
    screen.getByText("The paid plans aren't on sale yet."),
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
  show(<PaidPage workspaceKey="k1" wanted="starter" />);
  expect(await screen.findByText("Checking your payment")).toBeInTheDocument();
  await vi.advanceTimersByTimeAsync(3500);
  expect(await screen.findByText("You're on Starter")).toBeInTheDocument();
  await vi.advanceTimersByTimeAsync(10_000);
  expect(calls).toHaveLength(2);
});

const Both = () => {
  const me = useMe();
  return me.data ? <PaidPage workspaceKey="k1" wanted="pro" /> : null;
};

test("the sidebar learns about a new plan", async () => {
  const calls = fakeApi({
    "GET /me": { paid: true, plan: "starter" },
    "POST /plan/refresh": plan({ ...PAID, plan: "pro" }),
  });
  show(<Both />);
  expect(await screen.findByText("You're on Pro")).toBeInTheDocument();
  await vi.waitFor(() =>
    expect(
      calls.filter(({ route }) => route === "GET /me").length,
    ).toBeGreaterThan(1),
  );
});

test("a payment that isn't there after two minutes isn't promised", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  fakeApi({ "POST /plan/refresh": plan() });
  show(<PaidPage workspaceKey="k1" wanted="starter" />);
  await vi.advanceTimersByTimeAsync(130_000);
  expect(
    await screen.findByText("We don't see your payment yet"),
  ).toBeInTheDocument();
});
