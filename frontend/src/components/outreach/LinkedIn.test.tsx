import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import type { Item } from "@/lib/api";
import { fakeApi, item, show } from "../../../tests/data";
import { ItemDetail } from "./ItemDetail";

const URL = "/workspaces/k1/outreach/1";
const PAGE = "https://www.linkedin.com/in/anna";
const detail = (changes: Partial<Item>) =>
  show(
    <ItemDetail
      workspaceKey="k1"
      item={item({ linkedin: PAGE, ...changes })}
      footer=""
      hasAddress
      onDone={() => {}}
    />,
  );
const button = (name: string) => screen.getByRole("button", { name });
const openTab = () =>
  userEvent.click(screen.getByRole("tab", { name: "LinkedIn" }));

test("copies the note, opens their page and remembers it was sent", async () => {
  const user = userEvent.setup();
  const calls = fakeApi({});
  const open = vi.spyOn(window, "open").mockReturnValue(null);
  detail({ status: "no_email", email: "" });
  expect(screen.getByRole("tab", { name: "Email" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await openTab();
  await user.type(screen.getByLabelText("LinkedIn note"), "Hi Anna");
  await user.click(button("Copy note and open LinkedIn"));
  expect(open).toHaveBeenCalledWith(PAGE, "_blank", "noopener");
  expect(await navigator.clipboard.readText()).toBe("Hi Anna");
  await user.click(button("I sent it"));
  await waitFor(() =>
    expect(calls.map((c) => c.route)).toContain(`POST ${URL}/outcome`),
  );
  const routes = calls.map((c) => c.route);
  expect(routes.indexOf(`PUT ${URL}/linkedin`)).toBeLessThan(
    routes.indexOf(`POST ${URL}/outcome`),
  );
  expect(calls.find((c) => c.route === `POST ${URL}/outcome`)?.body).toEqual({
    action: "connected",
    reason: "",
  });
});

test("once asked, it's about the message, with where we got their details", async () => {
  const user = userEvent.setup();
  fakeApi({});
  vi.spyOn(window, "open").mockReturnValue(null);
  detail({
    status: "no_email",
    linkedin_at: "2026-12-24T10:00:00Z",
    linkedin_message: "Do you test people?",
    source_note: "Found through Icypeas.",
  });
  await openTab();
  expect(screen.queryByLabelText("LinkedIn note")).not.toBeInTheDocument();
  await user.click(button("Copy message and open LinkedIn"));
  expect(await navigator.clipboard.readText()).toBe(
    "Do you test people?\n\nFound through Icypeas. Not relevant? Just say so.",
  );
  expect(button("They replied")).toBeEnabled();
});

test("we write one for them", async () => {
  fakeApi({
    [`POST ${URL}/linkedin/write`]: item({
      linkedin_note: "Hi Anna, a note",
      linkedin_message: "A message",
    }),
  });
  detail({ status: "no_email", email: "" });
  await openTab();
  await userEvent.click(button("Write it for me"));
  expect(await screen.findByLabelText("LinkedIn note")).toHaveValue(
    "Hi Anna, a note",
  );
  expect(screen.queryByText("Write it for me")).not.toBeInTheDocument();
});

test("an email draft that never went out isn't shown as sent", () => {
  fakeApi({});
  detail({
    status: "replied",
    linkedin_at: "2026-12-24T10:00:00Z",
    linkedin_note: "My note",
  });
  expect(screen.getByText("My note")).toBeInTheDocument();
  expect(screen.queryByText("Hi Anna")).not.toBeInTheDocument();
});

test("nothing about LinkedIn without a page", () => {
  fakeApi({});
  detail({ linkedin: "", status: "no_email" });
  expect(screen.queryByRole("tab")).not.toBeInTheDocument();
});
