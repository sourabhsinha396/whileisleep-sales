import { screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { Outcomes } from "@/components/outreach/Outcomes";
import type { Today } from "@/lib/api";

import { show } from "../../../tests/data";

const today = (meetings: number) =>
  ({
    funnel: { found: 12, emails: 5, sent: 4, replied: 1, meetings },
    days: [
      { day: "2026-12-23", sent: 3, replied: 0 },
      { day: "2026-12-24", sent: 1, replied: 1 },
    ],
  }) as Today;

test("shows what came of it, and no meetings until there is one", () => {
  const { unmount } = show(<Outcomes today={today(0)} />);
  expect(screen.getByText("Emails found").nextSibling).toHaveTextContent("5");
  expect(screen.getByText("4 sent")).toBeInTheDocument();
  expect(screen.queryByText("Meetings")).toBeNull();
  unmount();
  show(<Outcomes today={today(1)} />);
  expect(screen.getByText("Meetings")).toBeInTheDocument();
});
