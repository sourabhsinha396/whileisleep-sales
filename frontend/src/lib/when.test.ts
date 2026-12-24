import { expect, test } from "vitest";

import { dayName } from "./when";

test("the next two days have a name", () => {
  const now = new Date(2027, 0, 13, 23, 30);
  expect(dayName(new Date(2027, 0, 13, 23, 50).toISOString(), now)).toBe(
    "today",
  );
  // Minutes away, but another day.
  expect(dayName(new Date(2027, 0, 14, 0, 10).toISOString(), now)).toBe(
    "tomorrow",
  );
  expect(dayName(new Date(2027, 0, 18, 9).toISOString(), now)).toContain("18");
});
