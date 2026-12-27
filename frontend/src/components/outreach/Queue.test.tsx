import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { fakeApi, item, show, workspace } from "../../../tests/data";
import { Queue } from "./Queue";

const DRAFT = "PUT /workspaces/k1/outreach/1/draft";
const OUTCOME = "POST /workspaces/k1/outreach/1/outcome";

const queue = (items = [item()]) =>
  show(
    <Queue
      workspaceKey="k1"
      items={items}
      footer="1 Road, Pune"
      hasAddress
      empty="Nobody"
    />,
  );

test("the first one is open, and J and K move", async () => {
  fakeApi({});
  queue([item(), item({ id: 2, name: "Bo Li" })]);
  expect(screen.getByRole("heading", { name: "Anna Ek" })).toBeInTheDocument();
  await userEvent.keyboard("j");
  expect(screen.getByRole("heading", { name: "Bo Li" })).toBeInTheDocument();
  await userEvent.keyboard("jk");
  expect(screen.getByRole("heading", { name: "Anna Ek" })).toBeInTheDocument();
});

test("someone we found has their email looked for on request", async () => {
  const calls = fakeApi({
    "GET /workspaces/k1/outreach": {
      items: [],
      counts: {},
      month: null,
      email_credits: 2,
      emails_left: 1,
    },
  });
  queue([item({ status: "lead", email: "" })]);
  expect(await screen.findByText(/find 1 more email on/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Find email" }));
  await waitFor(() =>
    expect(calls.map((c) => c.route)).toContain(
      "POST /workspaces/k1/outreach/1/find",
    ),
  );
});

test("with none left, it says what the paid plan gives", async () => {
  fakeApi({
    "GET /workspaces/k1/outreach": { items: [], month: null, emails_left: 0 },
  });
  queue([item({ status: "lead", email: "" })]);
  expect(await screen.findByText(/part of the paid plan/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Find email" })).toBeDisabled();
});

test("the first email says where we got their details", () => {
  fakeApi({});
  queue([item({ source_note: "Found through Icypeas." })]);
  expect(
    screen.getByText(/Found through Icypeas\.\s+1 Road, Pune/),
  ).toBeInTheDocument();
});

test("changes are saved before it is marked as sent", async () => {
  const calls = fakeApi({});
  queue();
  await userEvent.type(screen.getByLabelText("Message"), "!");
  await userEvent.click(screen.getByRole("button", { name: "I sent it" }));
  await waitFor(() => expect(calls.map((c) => c.route)).toContain(OUTCOME));
  const routes = calls.map((c) => c.route);
  expect(routes.indexOf(DRAFT)).toBeLessThan(routes.indexOf(OUTCOME));
  expect(calls.find((c) => c.route === DRAFT)?.body).toMatchObject({
    body: "Hi Anna!",
  });
});

test("it isn't marked as sent when the changes can't be saved", async () => {
  const calls = fakeApi({ [DRAFT]: new Error("No") });
  queue();
  await userEvent.type(screen.getByLabelText("Message"), "!");
  await userEvent.click(screen.getByRole("button", { name: "I sent it" }));
  expect(await screen.findByText(/weren't saved/)).toBeInTheDocument();
  expect(calls.map((c) => c.route)).not.toContain(OUTCOME);
});

test("typing the shortcut letters in the message does nothing else", async () => {
  const calls = fakeApi({});
  queue();
  await userEvent.type(screen.getByLabelText("Message"), "dsj");
  expect(calls.map((c) => c.route)).not.toContain(OUTCOME);
});

test("skipping keeps the reason and can be undone", async () => {
  const calls = fakeApi({});
  queue();
  await userEvent.click(screen.getByRole("button", { name: "Skip" }));
  expect(await screen.findAllByRole("menuitem")).toHaveLength(2);
  await userEvent.click(
    screen.getByRole("menuitem", { name: "Not a good lead" }),
  );
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "Wrong person" }),
  );
  await userEvent.click(await screen.findByRole("button", { name: "Undo" }));
  await waitFor(() =>
    expect(calls.filter((c) => c.route === OUTCOME).map((c) => c.body)).toEqual(
      [
        { action: "skip", reason: "wrong_person" },
        { action: "undo", reason: "" },
      ],
    ),
  );
});

test("Gmail opens in the product's own account", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace({
      sender_email: "team@us.com",
      mail_app: "gmail",
    }),
  });
  queue();
  const link = await screen.findByRole("link", { name: "Open in Gmail" });
  const url = new URL(link.getAttribute("href") ?? "");
  expect(url.host).toBe("mail.google.com");
  expect(url.searchParams.get("authuser")).toBe("team@us.com");
  expect(url.searchParams.get("body")).toBe("Hi Anna\n\n1 Road, Pune");
  expect(link).toHaveAttribute("target", "_blank");
});

test("a mail app can't be told the account, so we say which", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace({ sender_email: "team@us.com" }),
  });
  queue();
  expect(await screen.findByText("Send it from team@us.com.")).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Open in email" }).getAttribute("href"),
  ).toMatch(/^mailto:/);
});

test("a hidden address can't be written to", () => {
  fakeApi({});
  queue([item({ email: "a****@hirely.com", email_hidden: true })]);
  expect(screen.queryByLabelText("Message")).not.toBeInTheDocument();
  expect(screen.queryByText("Open in email")).not.toBeInTheDocument();
});

test("an empty email can't be sent", () => {
  fakeApi({});
  queue([item({ body: "", subject: "" })]);
  expect(screen.getByRole("button", { name: "I sent it" })).toBeDisabled();
});

const due = (changes = {}) =>
  item({
    status: "sent",
    sent_at: "2026-12-01T10:00:00Z",
    follow_up_due: true,
    follow_up_on: "2026-12-05T10:00:00Z",
    follow_up: "One more thing",
    ...changes,
  });

test("a follow-up is saved, then marked as sent", async () => {
  const calls = fakeApi({});
  queue([due()]);
  expect(screen.getByText("Hi Anna")).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText("Follow-up message"), "!");
  await userEvent.click(screen.getByRole("button", { name: "I sent it" }));
  await waitFor(() =>
    expect(calls).toEqual(
      expect.arrayContaining([
        {
          route: DRAFT,
          body: expect.objectContaining({ follow_up: "One more thing!" }),
        },
        { route: OUTCOME, body: { action: "followed_up", reason: "" } },
      ]),
    ),
  );
});

test("an empty follow-up can't be sent, but it can be stopped", async () => {
  const calls = fakeApi({});
  queue([due({ follow_up: "" })]);
  expect(screen.getByRole("button", { name: "I sent it" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Stop" }));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "Don't follow up" }),
  );
  await waitFor(() =>
    expect(calls).toContainEqual({
      route: OUTCOME,
      body: { action: "stop", reason: "" },
    }),
  );
});

test("one that isn't due yet says when it comes back", () => {
  fakeApi({});
  queue([due({ follow_up_due: false, followed_up: ["The first one"] })]);
  expect(screen.getByText(/^Follow up on .*5/)).toBeInTheDocument();
  expect(screen.getByText("The first one")).toBeInTheDocument();
  expect(screen.queryByLabelText("Follow-up message")).not.toBeInTheDocument();
});

test("someone's LinkedIn and company size stay once we have their email", () => {
  fakeApi({});
  queue([
    item({
      linkedin: "https://www.linkedin.com/in/anna",
      headline: "Hiring is a craft",
      bio: "I built three teams.",
      company_size: 1200,
    }),
  ]);
  expect(screen.getByRole("link", { name: "LinkedIn" })).toHaveAttribute(
    "href",
    "https://www.linkedin.com/in/anna",
  );
  expect(screen.getByText(/1,200 people/)).toBeInTheDocument();
  // Their headline mostly repeats their role, so only their agent gets it.
  expect(screen.queryByText("Hiring is a craft")).not.toBeInTheDocument();
});
