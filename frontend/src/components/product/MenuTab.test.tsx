import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { AppShell } from "@/components/shell/AppShell";
import { fakeApi, show, workspace } from "../../../tests/data";
import { MenuTab } from "./MenuTab";

vi.mock("next/navigation", () => ({
  usePathname: () => "/w/k1/settings",
  useRouter: () => ({ replace: vi.fn() }),
}));

test("a page they don't use is switched off, and another back on", async () => {
  const calls = fakeApi({});
  show(<MenuTab workspace={workspace({ hidden_pages: ["x"] })} />);
  expect(screen.getByRole("switch", { name: "Show X" })).not.toBeChecked();
  await userEvent.click(screen.getByRole("switch", { name: "Show Reddit" }));
  await userEvent.click(screen.getByRole("switch", { name: "Show X" }));
  await waitFor(() => expect(calls).toHaveLength(2));
  expect(calls.map((c) => c.body)).toEqual([
    { hidden_pages: ["x", "reddit"] },
    { hidden_pages: [] },
  ]);
});

test("the menu leaves out what they hid", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace({ hidden_pages: ["x", "shorts"] }),
    "GET /workspaces/k1/steps": [],
    "GET /me": {
      email: "me@shop.com",
      name: "",
      paid: false,
      plan: "starter",
      confirm_email: false,
      workspaces: [{ key: "k1", name: "Tests4Hire", website: "" }],
    },
  });
  show(<AppShell workspaceKey="k1">Page</AppShell>);
  expect(await screen.findByRole("link", { name: "Reddit" })).toBeVisible();
  await waitFor(() =>
    expect(screen.queryByRole("link", { name: "X" })).not.toBeInTheDocument(),
  );
  expect(screen.queryByRole("link", { name: "3D Shorts" })).toBeNull();
  expect(screen.getByRole("link", { name: "Outreach" })).toBeVisible();
});
