import { expect, test } from "vitest";

import { gmailLink, mailto, titleOf, withFooter } from "./text";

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

test("the Gmail link names the account and keeps the text", () => {
  const link = new URL(
    gmailLink(
      { email: "a+b@shop.com" },
      "Tea & cups?",
      "Hi,\n\n50% off",
      "team@us.com",
    ),
  );
  expect(Object.fromEntries(link.searchParams)).toEqual({
    authuser: "team@us.com",
    view: "cm",
    fs: "1",
    to: "a+b@shop.com",
    su: "Tea & cups?",
    body: "Hi,\n\n50% off",
  });
  expect(gmailLink({ email: "a@b.co" }, "s", "b", "")).not.toContain(
    "authuser",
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
