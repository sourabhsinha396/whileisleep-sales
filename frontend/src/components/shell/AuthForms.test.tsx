import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import { fakeApi, show } from "../../../tests/data";
import { ConfirmEmail, ForgotForm, ResetForm, SignupForm } from "./AuthForms";

const replace = vi.fn();
let query = "token=1-abc";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  useSearchParams: () => new URLSearchParams(query),
}));

beforeEach(() => {
  replace.mockClear();
  query = "token=1-abc";
});

test("asking for a new password never says whether there is an account", async () => {
  fakeApi({});
  show(<ForgotForm />);
  await userEvent.type(screen.getByLabelText("Email"), "a@b.co");
  await userEvent.click(
    screen.getByRole("button", { name: "Email me a link" }),
  );
  expect(await screen.findByText(/If a@b.co has an account/)).toBeVisible();
});

test("a new password is saved with the link's token, then they are in", async () => {
  const calls = fakeApi({
    "POST /reset-password": { workspaces: [{ key: "k1" }] },
  });
  show(<ResetForm />);
  await userEvent.type(screen.getByLabelText("New password"), "long-enough");
  await userEvent.click(
    screen.getByRole("button", { name: "Save and log in" }),
  );
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/w/k1/today"));
  expect(calls[0].body).toEqual({ password: "long-enough", token: "1-abc" });
});

test("opening the link confirms the email", async () => {
  const calls = fakeApi({});
  show(<ConfirmEmail />);
  expect(await screen.findByText("Your email is confirmed")).toBeVisible();
  expect(calls[0].body).toEqual({ token: "1-abc" });
});

test("a link that is too old says so", async () => {
  fakeApi({ "POST /confirm-email": new Error("This link is too old.") });
  show(<ConfirmEmail />);
  expect(await screen.findByText("This link is too old.")).toBeVisible();
});

test("signing up leads to Get started", async () => {
  query = "";
  fakeApi({ "POST /signup": { workspaces: [{ key: "k1" }] } });
  show(<SignupForm />);
  await userEvent.type(screen.getByLabelText("Your website"), "shop.com");
  await userEvent.type(screen.getByLabelText(/email/i), "a@b.co");
  await userEvent.type(screen.getByLabelText("Password"), "long-enough");
  await userEvent.click(screen.getByRole("button", { name: "Create account" }));
  await waitFor(() => expect(replace).toHaveBeenCalledWith("/w/k1/start"));
});
