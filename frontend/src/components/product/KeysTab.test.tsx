import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import type { ApiKey } from "@/lib/api";
import { fakeApi, show } from "../../../tests/data";
import { KeysTab, SERVICES } from "./KeysTab";

const none: ApiKey[] = SERVICES.map(({ service }) => ({
  service,
  ending: "",
  daily_limit: 20,
  used_today: 0,
}));
const me = {
  email: "me@shop.com",
  paid: false,
  workspaces: [],
};

test("a key is added, shown by its ending only, and removed", async () => {
  const withX = none.map((key) =>
    key.service === "x" ? { ...key, ending: "9f2c", used_today: 3 } : key,
  );
  const calls = fakeApi({
    "GET /me": me,
    "GET /keys": none,
    "PUT /keys/x": withX,
    "PATCH /keys/x": withX.map((key) => ({ ...key, daily_limit: 50 })),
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
    // The limit starts at one that suits the service.
    body: { value: "AAAA-token-9f2c", daily_limit: 20 },
  });
  expect(screen.getByText(/3 of 20 requests today/)).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", {
      name: "Change the daily limit of your X key",
    }),
  );
  const field = screen.getByLabelText("Most requests a day");
  await userEvent.clear(field);
  await userEvent.type(field, "50");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText(/3 of 50 requests today/)).toBeVisible();
  expect(calls).toContainEqual({
    route: "PATCH /keys/x",
    body: { daily_limit: 50 },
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
