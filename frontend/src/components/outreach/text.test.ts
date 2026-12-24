import { expect, test } from "vitest";

import { mailto, titleOf, withFooter } from "./text";

test("the mail link keeps line breaks and special characters", () => {
  const link = mailto(
    { email: "a+b@shop.com" },
    "Tea & cups?",
    "Hi,\n\n50% off",
  );
  expect(link).toBe(
    "mailto:a%2Bb@shop.com?subject=Tea%20%26%20cups%3F&body=Hi%2C%0D%0A%0D%0A50%25%20off",
  );
});

test("an address can't add its own fields to the mail link", () => {
  expect(mailto({ email: "a@b.co?bcc=x@y.co" }, "s", "b")).not.toContain(
    "?bcc",
  );
});

test("the footer goes under the message", () => {
  expect(withFooter("Hi \n", "1 Road")).toBe("Hi\n\n1 Road");
  expect(withFooter("", "1 Road")).toBe("1 Road");
});

test("a person without a name goes by their company", () => {
  expect(titleOf({ name: "", company: "Shop", domain: "shop.com" })).toBe(
    "Shop",
  );
});
