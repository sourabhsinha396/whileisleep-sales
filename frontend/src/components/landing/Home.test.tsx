import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import { fakeApi, show } from "../../../tests/data";
import { Footer } from "./Footer";
import { Home } from "./Home";
import { ProductDemo } from "./ProductDemo";

// jsdom has neither, and the drawings start with them.
beforeEach(() => {
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

test("visitors are led to signing up, and members to the app", async () => {
  fakeApi({ "GET /me": new Error("no") });
  const { unmount } = show(<Home />);
  expect(
    screen.getAllByRole("link", { name: "Start free" })[0],
  ).toHaveAttribute("href", "/signup");
  unmount();
  fakeApi({ "GET /me": { email: "a@b.co", workspaces: [] } });
  show(<Home />);
  expect(
    (await screen.findAllByRole("link", { name: "Open the app" }))[0],
  ).toHaveAttribute("href", "/app");
});

test("the demo shows the feature they pick", async () => {
  show(<ProductDemo />);
  await userEvent.click(screen.getByRole("button", { name: "YouTube" }));
  expect(screen.getByRole("button", { name: "YouTube" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  expect(screen.getByText("Views of each video")).toBeInTheDocument();
});

test("whoever wants less motion sees how it ends", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  show(<ProductDemo />);
  await userEvent.click(screen.getByRole("button", { name: "YouTube" }));
  expect(screen.getByText("An idea for your own")).toBeInTheDocument();
});

test("the footer leads to the pages, and to the files for agents", () => {
  show(<Footer />);
  const footer = within(screen.getByRole("contentinfo"));
  expect(footer.queryByRole("link", { name: "Guide" })).toBeNull();
  expect(footer.getByRole("link", { name: "llms.txt" })).toHaveAttribute(
    "href",
    "/llms.txt",
  );
});
