import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import { fakeApi, show, workspace } from "../../../tests/data";
import { ProductPage } from "./ProductPage";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("tab=audiences"),
  usePathname: () => "/w/k1/product",
  useRouter: () => ({ replace: vi.fn() }),
}));

const FIELDS = {
  name: "Clinics",
  problem: "No-shows",
  offer: "",
  role: "Owner",
  not_fit: "",
  countries: ["DE"],
  size_min: null,
  size_max: 20,
  for_work: true,
};

const open = async () => {
  const calls = fakeApi({
    "GET /workspaces/k1": workspace({
      audiences: [{ id: 7, ...FIELDS }],
      audiences_confirmed: true,
    }),
    "GET /workspaces/k1/suggestions": [],
    "PUT /workspaces/k1/audiences/7": { id: 7, ...FIELDS },
  });
  show(<ProductPage workspaceKey="k1" />);
  await userEvent.click(
    await screen.findByText("Owner · Germany · Up to 20 people"),
  );
  return calls;
};
const saved = (calls: unknown[], changes: object) =>
  waitFor(() =>
    expect(calls).toContainEqual({
      route: "PUT /workspaces/k1/audiences/7",
      body: { ...FIELDS, ...changes },
    }),
  );

// Longer than usual: drawing every country is slow on a busy computer.
test("an audience says where and how big", async () => {
  const calls = await open();
  await userEvent.click(screen.getByRole("button", { name: "Remove Germany" }));
  await userEvent.click(
    screen.getByLabelText("Countries their companies are in"),
  );
  const search = await screen.findByLabelText("Search countries");
  // Pasted, and found by text: each letter draws the whole list, and roles are slow to look up in it.
  await userEvent.click(search);
  await userEvent.paste("nigeria");
  await userEvent.click(await screen.findByText("Nigeria"));
  await userEvent.clear(search);
  await userEvent.paste("uk");
  await userEvent.click(await screen.findByText("United Kingdom"));
  await userEvent.keyboard("{Escape}");
  await userEvent.type(
    screen.getByLabelText("Smallest company, in people"),
    "50",
  );
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  // The sizes were the wrong way round.
  await saved(calls, { countries: ["NG", "GB"], size_min: 20, size_max: 50 });
}, 20_000);

test("for private buyers it says we won't look by email", async () => {
  const calls = await open();
  await userEvent.click(screen.getByLabelText("Themselves, privately"));
  expect(screen.getByText(/we won't look for this group/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await saved(calls, { for_work: false });
});
