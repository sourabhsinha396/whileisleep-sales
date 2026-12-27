import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderToString } from "react-dom/server";
import { expect, test, vi } from "vitest";

import { safeNext } from "@/components/shell/AuthForms";
import { QueryProvider } from "@/lib/query";
import { fakeApi, show, workspace } from "../../../tests/data";
import { Connect } from "./Connect";
import { Ask } from "./ConnectPage";
import { Instructions } from "./Instructions";
import { Suggestions } from "./Suggestions";

const me = {
  email: "me@shop.com",
  name: "",
  paid: false,
  confirm_email: false,
  workspaces: [
    { key: "k1", name: "Tests4Hire", website: "" },
    { key: "k2", name: "Chat", website: "" },
  ],
};
const app = { name: "Claude", goes_to: "claude.ai" };

test("an agent only gets the products that were ticked", async () => {
  const calls = fakeApi({
    "POST /connect/allow": { url: "https://claude.ai/x" },
  });
  const onAnswer = vi.fn();
  show(<Ask app={app} me={me} asked={{ state: "s" }} onAnswer={onAnswer} />);
  expect(screen.getByText("claude.ai")).toBeInTheDocument();
  await userEvent.click(screen.getByLabelText("Chat"));
  await userEvent.click(screen.getByRole("button", { name: "Allow" }));
  await waitFor(() =>
    expect(onAnswer).toHaveBeenCalledWith("https://claude.ai/x"),
  );
  expect(calls[0].body).toEqual({ state: "s", workspaces: ["k1"] });
});

test("nothing can be allowed without a product", async () => {
  fakeApi({});
  show(<Ask app={app} me={me} asked={{}} onAnswer={vi.fn()} />);
  await userEvent.click(screen.getByLabelText("Chat"));
  await userEvent.click(screen.getByLabelText("Tests4Hire"));
  expect(screen.getByRole("button", { name: "Allow" })).toBeDisabled();
});

test("logging in only leads back to the connect page", () => {
  expect(safeNext("/connect?client_id=1")).toBe("/connect?client_id=1");
  for (const next of [
    "https://evil.test",
    "//evil.test",
    "/connect.evil",
    null,
  ])
    expect(safeNext(next)).toBeNull();
});

test("a suggestion is added with one click", async () => {
  const calls = fakeApi({
    "GET /workspaces/k1/suggestions": [
      {
        id: 4,
        kind: "fact",
        why: "On your homepage",
        fields: { kind: "proof", text: "Used by 12 teams" },
      },
      {
        id: 5,
        kind: "audience",
        why: "",
        fields: { name: "Recruiters", problem: "" },
      },
    ],
  });
  show(<Suggestions workspaceKey="k1" kind="fact" />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Add: Used by 12 teams" }),
  );
  expect(screen.queryByText("Recruiters")).toBeNull();
  expect(calls.map((c) => c.route)).toContain(
    "POST /workspaces/k1/suggestions/4/accept",
  );
});

test("the Agent page renders on the server, which has no window", () => {
  const { window } = globalThis;
  vi.stubGlobal("window", undefined);
  try {
    const html = renderToString(
      <QueryProvider>
        <Connect workspaceKey="k1" />
      </QueryProvider>,
    );
    expect(html).toContain("/mcp");
  } finally {
    vi.stubGlobal("window", window);
  }
});

test("it says so once an agent has signed in", async () => {
  fakeApi({
    "GET /connections": [
      { id: 1, name: "Codex", workspaces: [], last_used_at: null },
    ],
  });
  show(<Connect workspaceKey="k1" />);
  expect(await screen.findByText("Codex is connected")).toBeVisible();
  // On the web only they can add us, so they get the address first.
  expect(screen.getByText(/\/mcp$/)).toBeVisible();
});

test("instructions are saved, and a suggestion waits until they are", async () => {
  const text = "Then use careers@";
  const calls = fakeApi({
    "GET /workspaces/k1": workspace({ agent_instructions: "Careers pages" }),
    "GET /workspaces/k1/suggestions": [
      { id: 6, kind: "instruction", why: "", fields: { text } },
    ],
    "PATCH /workspaces/k1": {},
  });
  show(<Instructions workspaceKey="k1" />);
  const box = await screen.findByLabelText("For Tests4Hire");
  expect(box).toHaveValue("Careers pages");
  const add = await screen.findByRole("button", { name: `Add: ${text}` });
  expect(add).toBeEnabled();
  await userEvent.type(box, " first");
  expect(add).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(add).toBeEnabled());
  expect(calls.find((c) => c.route.startsWith("PATCH"))?.body).toEqual({
    agent_instructions: "Careers pages first",
  });
});
