import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import { ItemDetail } from "@/components/outreach/ItemDetail";
import type { Mailbox, Send, Sending } from "@/lib/api";
import { fakeApi, item, show } from "../../../tests/data";
import { Schedule } from "./Schedule";
import { SendingSetup } from "./SendingSetup";

let query = "";
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(query),
}));
beforeEach(() => {
  query = "";
});

const mailbox: Mailbox = {
  email: "me@shop.com",
  personal: false,
  mode: "ask",
  paused: false,
  problem: "",
  resting: false,
  daily_limit: 10,
  most: 40,
  timezone: "Asia/Kolkata",
  from_hour: 9,
  to_hour: 17,
  weekends: false,
  today: 5,
  today_used: 2,
  records_missing: [],
};
const send = (changes: Partial<Send> = {}): Send => ({
  id: 5,
  item: 1,
  kind: "first",
  status: "proposed",
  name: "Anna Ek",
  company: "Hirely",
  email: "anna@hirely.com",
  subject: "Your tests",
  body: "Hi Anna",
  send_at: null,
  sent_at: null,
  not_before: null,
  bounced: false,
  by_agent: true,
  note: "",
  ...changes,
});
const page = (changes: Partial<Sending> = {}): Sending => ({
  available: true,
  blocked: "",
  mailbox,
  proposed: [],
  planned: [],
  recent: [],
  ...changes,
});
const POST = "POST /workspaces/k1/sending";
const done = { planned: 1, problems: [], send_at: "2027-01-14T10:42:00Z" };
const detail = (changes = {}) =>
  show(
    <ItemDetail
      workspaceKey="k1"
      item={item(changes)}
      footer=""
      hasAddress
      onDone={() => {}}
    />,
  );

test("approving sends exactly what is on the screen", async () => {
  const calls = fakeApi({ [POST]: done });
  const both = [
    send(),
    send({ id: 6, item: 2, kind: "follow_up", body: "One more thing" }),
  ];
  show(<Schedule workspaceKey="k1" data={page({ proposed: both })} />);
  expect(screen.getByText("Hi Anna")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Approve all 2" }));
  await waitFor(() =>
    expect(calls[0]).toEqual({
      route: POST,
      body: {
        emails: [
          { item: 1, subject: "Your tests", body: "Hi Anna" },
          { item: 2, subject: "", body: "One more thing" },
        ],
      },
    }),
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Nobody answered, approve" }),
  );
  await waitFor(() =>
    expect(calls.at(-1)?.body).toMatchObject({
      emails: [{ item: 2, nobody_answered: true }],
    }),
  );
});

test("what failed says why", () => {
  fakeApi({});
  const failed = send({ status: "failed", note: "Look in your Sent folder." });
  show(<Schedule workspaceKey="k1" data={page({ recent: [failed] })} />);
  expect(screen.getByText("Look in your Sent folder.")).toBeInTheDocument();
});

test("without an account it says how to begin", () => {
  fakeApi({});
  show(<Schedule workspaceKey="k1" data={page({ mailbox: null })} />);
  expect(screen.getByRole("link", { name: "Connect Gmail" })).toHaveAttribute(
    "href",
    "/w/k1/outreach?tab=autopilot",
  );
});

test("a refusal on Google's page is explained", () => {
  query = "tab=autopilot&google=refused";
  fakeApi({});
  show(<SendingSetup workspaceKey="k1" data={page({ mailbox: null })} />);
  expect(screen.getByRole("alert")).toHaveTextContent("permission");
});

test("on the free plan the button says what it takes", async () => {
  const calls = fakeApi({});
  const blocked = "This is part of the paid plan.";
  show(
    <SendingSetup workspaceKey="k1" data={page({ mailbox: null, blocked })} />,
  );
  await userEvent.click(screen.getByRole("button", { name: "Connect Google" }));
  expect(await screen.findByText(blocked)).toBeInTheDocument();
  expect(calls).toEqual([]);
});

test("autopilot needs the warning read first", async () => {
  const calls = fakeApi({});
  show(<SendingSetup workspaceKey="k1" data={page()} />);
  await userEvent.click(screen.getByRole("radio", { name: /Autopilot/ }));
  expect(screen.getByText(/Before you use autopilot/)).toBeInTheDocument();
  const on = screen.getByRole("button", { name: "Turn on autopilot" });
  expect(on).toBeDisabled();
  expect(calls).toEqual([]);
  await userEvent.click(screen.getByRole("checkbox", { name: /I understand/ }));
  await userEvent.click(on);
  await waitFor(() =>
    expect(calls[0]).toEqual({
      route: "POST /workspaces/k1/sending/mode",
      body: { mode: "auto", understood: true },
    }),
  );
});

test("sending can be paused, and lost permission asked for again", async () => {
  const calls = fakeApi({});
  const { unmount } = show(<SendingSetup workspaceKey="k1" data={page()} />);
  await userEvent.click(screen.getByRole("button", { name: "Pause" }));
  await waitFor(() => expect(calls[0].body).toEqual({ paused: true }));
  unmount();
  const lost = {
    ...mailbox,
    paused: true,
    problem: "Google no longer lets us. Connect it again.",
  };
  show(<SendingSetup workspaceKey="k1" data={page({ mailbox: lost })} />);
  expect(
    screen.getByRole("button", { name: "Connect again" }),
  ).toBeInTheDocument();
});

test("with an account connected, Send schedules the draft", async () => {
  const calls = fakeApi({
    "GET /workspaces/k1/sending": page(),
    [POST]: done,
  });
  detail();
  await userEvent.click(await screen.findByRole("button", { name: "Send" }));
  await waitFor(() =>
    expect(calls.find((c) => c.route === POST)?.body).toEqual({
      emails: [{ item: 1, subject: "Your tests", body: "Hi Anna" }],
    }),
  );
  expect(await screen.findByText(/^Goes out/)).toBeInTheDocument();
});

test("one we sent can be marked as returned", async () => {
  const ours = send({ status: "sent" });
  const calls = fakeApi({
    "GET /workspaces/k1/sending": page({ recent: [ours] }),
  });
  detail({ status: "sent", sent_at: "2026-12-20T10:00:00Z" });
  await userEvent.click(
    await screen.findByRole("button", { name: "It came back" }),
  );
  await waitFor(() =>
    expect(calls.map((c) => c.route)).toContain(
      "POST /workspaces/k1/sending/bounced",
    ),
  );
});
