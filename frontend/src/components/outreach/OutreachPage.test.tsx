import { screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";

import { fakeApi, item, show, workspace } from "../../../tests/data";
import { OutreachPage } from "./OutreachPage";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn() }),
  usePathname: () => "/w/k1/outreach",
  useSearchParams: () => new URLSearchParams("tab=sent"),
}));

test("someone who answered is marked in the Sent list", async () => {
  fakeApi({
    "GET /workspaces/k1": workspace(),
    "GET /workspaces/k1/today": { items: [], footer: "" },
    "GET /workspaces/k1/outreach": {
      items: [item({ status: "replied", sent_at: "2026-12-20T10:00:00Z" })],
      counts: { sent: 1 },
      month: null,
    },
  });
  show(<OutreachPage workspaceKey="k1" />);
  expect(
    await screen.findByRole("button", { name: /Anna Ek.*Replied/ }),
  ).toBeInTheDocument();
  expect(screen.queryByRole("tab", { name: /Replied/ })).toBeNull();
});
