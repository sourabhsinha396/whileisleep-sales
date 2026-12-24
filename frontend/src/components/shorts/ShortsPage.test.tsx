import { screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { fakeApi, show } from "../../../tests/data";
import { ShortsPage } from "./ShortsPage";

const open = (me: object) => {
  fakeApi({ "GET /me": me, "GET /workspaces/k1": { name: "Acme" } });
  show(<ShortsPage workspaceKey="k1" email="team@acme.test" />);
};

test.each([
  { paid: false, plan: "starter" },
  { paid: true, plan: "starter" },
  { paid: false, plan: "pro" },
])("without Pro, the videos lead to the plans: %o", async (me) => {
  open(me);
  expect(
    await screen.findByRole("link", { name: "See the Pro plan" }),
  ).toHaveAttribute("href", "/w/k1/settings?tab=plan");
  expect(screen.queryByText("Plan my videos")).not.toBeInTheDocument();
  expect(document.querySelectorAll("iframe")).toHaveLength(3);
});

test("on Pro, they write to the team to plan their videos", async () => {
  open({ paid: true, plan: "pro" });
  await screen.findByText("3D Shorts for Acme");
  expect(
    await screen.findByRole("link", { name: "Plan my videos" }),
  ).toHaveAttribute(
    "href",
    "mailto:team@acme.test?subject=3D%20Shorts%20for%20Acme",
  );
});
