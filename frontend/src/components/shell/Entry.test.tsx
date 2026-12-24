import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import { fakeApi, show } from "../../../tests/data";
import { Entry } from "./Entry";

const router = { replace: vi.fn(), push: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router }));

beforeEach(() => {
  router.replace.mockClear();
  router.push.mockClear();
});

const me = { email: "me@shop.com", name: "", paid: false, plan: "starter" };

test("an account without a product can add one", async () => {
  fakeApi({
    "GET /me": { ...me, workspaces: [] },
    "POST /workspaces": { key: "k9" },
  });
  show(<Entry />);
  expect(await screen.findByText(/signed in as me@shop.com/)).toBeVisible();
  await userEvent.type(screen.getByLabelText("Its website"), "shop.com");
  await userEvent.click(screen.getByRole("button", { name: "Add it" }));
  await waitFor(() => expect(router.push).toHaveBeenCalledWith("/w/k9/start"));
});

test("or log out, which leads to the homepage", async () => {
  const assign = vi.fn();
  const calls = fakeApi({
    "GET /me": { ...me, workspaces: [] },
    "POST /logout": { ok: true },
  });
  show(<Entry />);
  const button = await screen.findByRole("button", { name: "Log out" });
  vi.stubGlobal("location", { href: window.location.href, assign });
  await userEvent.click(button);
  await waitFor(() => expect(assign).toHaveBeenCalledWith("/"));
  expect(calls.map((c) => c.route)).toContain("POST /logout");
  vi.unstubAllGlobals();
});

test("with a product it goes straight there", async () => {
  fakeApi({ "GET /me": { ...me, workspaces: [{ key: "k1" }] } });
  show(<Entry />);
  await waitFor(() =>
    expect(router.replace).toHaveBeenCalledWith("/w/k1/today"),
  );
});

test("signed out means logging in, but a broken server doesn't", async () => {
  const answer = (status: number) =>
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("{}", { status })),
    );
  answer(500);
  const { unmount } = show(<Entry />);
  expect(
    await screen.findByRole("button", { name: "Try again" }),
  ).toBeVisible();
  expect(router.replace).not.toHaveBeenCalled();
  unmount();
  answer(401);
  show(<Entry />);
  await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
});
