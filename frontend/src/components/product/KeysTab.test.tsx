import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { ApiKey } from "@/lib/api";
import { fakeApi, show } from "../../../tests/data";
import { KeysTab, SERVICES } from "./KeysTab";

const none: ApiKey[] = SERVICES.map(({ service }) => ({ service, ending: "" }));
const me = {
  email: "me@shop.com",
  paid: false,
  plan: "starter",
  workspaces: [],
};

test("a key is added, shown by its ending only, and removed", async () => {
  const withX = none.map((key) =>
    key.service === "x" ? { ...key, ending: "9f2c" } : key,
  );
  const calls = fakeApi({
    "GET /me": me,
    "GET /keys": none,
    "PUT /keys/x": withX,
    "DELETE /keys/x": none,
  });
  show(<KeysTab />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Add your X key" }),
  );
  await userEvent.type(screen.getByLabelText("Your X key"), "AAAA-token-9f2c");
  await userEvent.click(screen.getByRole("button", { name: "Check and save" }));
  const row = (await screen.findByText("Ends in 9f2c")).closest("li");
  expect(calls).toContainEqual({
    route: "PUT /keys/x",
    body: { value: "AAAA-token-9f2c" },
  });
  expect(screen.queryByDisplayValue("AAAA-token-9f2c")).toBeNull();
  // We choose posts with AI, which a free account has to bring too.
  expect(
    within(row as HTMLElement).getByText(/also needs your OpenRouter key/),
  ).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", { name: "Remove your X key" }),
  );
  expect(
    await screen.findByRole("button", { name: "Add your X key" }),
  ).toBeVisible();
});

test("a key the service refuses says so", async () => {
  fakeApi({
    "GET /me": me,
    "GET /keys": none,
    "PUT /keys/apify": new Error("Apify didn't accept this key."),
  });
  show(<KeysTab />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Add your Apify key" }),
  );
  await userEvent.type(screen.getByLabelText("Your Apify key"), "wrong-key-1");
  await userEvent.click(screen.getByRole("button", { name: "Check and save" }));
  expect(
    await screen.findByText("Apify didn't accept this key."),
  ).toBeVisible();
});
