"use client";

import { Check, Loader2 } from "lucide-react";
import { useState, useSyncExternalStore } from "react";

import { CopyLine } from "@/components/agent/CopyLine";
import { useConnections, useWorkspace } from "@/lib/query";
import { cn } from "@/lib/utils";

/** An agent on their computer sets itself up from one message. On the web, only they can add us. */
const AGENTS = {
  Claude: [
    "In Claude, open Settings, then Connectors.",
    "Add a custom connector with this address, and sign in.",
  ],
  ChatGPT: [
    "In ChatGPT, open Settings and find where apps or connectors are added. Turn on developer mode if it asks.",
    "Add this address, and sign in.",
  ],
  "Claude Code": null,
  Codex: null,
  "Another agent": null,
};
type AgentName = keyof typeof AGENTS;

const COMMANDS: Partial<Record<AgentName, (address: string) => string[]>> = {
  "Claude Code": (address) => [
    `claude mcp add --transport http --scope user whileisleep-sales ${address}`,
    "/mcp",
  ],
  Codex: (address) => [
    `codex mcp add whileisleep-sales --url ${address}`,
    "codex mcp login whileisleep-sales",
  ],
};

// Ends with drafts in their list: finding companies alone, an agent can do without us.
const FIRST =
  "Then find 5 companies that could need it now, find who to write to at each, and save a draft for each one in whileisleep, so that I can read and send them.";

/** What brings them back: new drafts every weekday. For any agent, since not all of them can schedule. */
const daily = (name: string) =>
  `If you can schedule tasks, also set one up for every weekday at 10 AM: first check my email for answers and mark them, write the follow-ups that are due, then find 10 new companies that need ${name} and save a draft for each in whileisleep.`;

const named = (name: string, website: string) =>
  website ? `${name} (${website})` : name;

/** What they send to an agent that can set itself up. No key: signing in happens in their browser. */
export const message = (name: string, website: string, origin: string) =>
  [
    `Help me find customers for ${named(name, website)}. Read ${origin}/llms.txt first and connect to it. Ask me before you install anything.`,
    FIRST,
    daily(name),
  ].join("\n\n");

export const firstJob = (name: string, website: string) =>
  [
    `Help me find customers for ${named(name, website)}, with whileisleep sales.`,
    FIRST,
    daily(name),
  ].join("\n\n");

const noSubscribe = () => () => {};

export function Connect({ workspaceKey }: { workspaceKey: string }) {
  const [agent, setAgent] = useState<AgentName>("Claude");
  const workspace = useWorkspace(workspaceKey).data;
  const name = workspace?.name ?? "my product";
  const website = workspace?.website ?? "";
  const connected = useConnections(true).data?.[0];
  const origin = useSyncExternalStore(
    noSubscribe,
    () => window.location.origin,
    // The server doesn't know it.
    () => "",
  );
  const address = `${origin}/mcp`;
  const local = /^https?:\/\/(localhost|127\.)/.test(origin);
  const byHand = AGENTS[agent];
  return (
    <div className="flex flex-col gap-4">
      <fieldset className="flex flex-wrap gap-1.5">
        <legend className="sr-only">Which agent do you use?</legend>
        {(Object.keys(AGENTS) as AgentName[]).map((option) => (
          <label
            key={option}
            className={cn(
              "btn cursor-pointer has-focus-visible:ring-3 has-focus-visible:ring-primary/30",
              option === agent
                ? "bg-primary-soft font-semibold! text-primary"
                : "btn-quiet",
            )}
          >
            <input
              type="radio"
              name="agent"
              className="sr-only"
              checked={option === agent}
              onChange={() => setAgent(option)}
            />
            {option}
          </label>
        ))}
      </fieldset>
      {byHand ? (
        <ol className="flex list-decimal flex-col gap-3 pl-5 text-sm marker:text-muted-foreground">
          <li>{byHand[0]}</li>
          <li>
            {byHand[1]}
            <div className="mt-2">
              <CopyLine label="the address" text={address} />
            </div>
          </li>
          <li>
            Start a new chat and send this.
            <div className="mt-2">
              <CopyLine
                label="the message"
                text={firstJob(name, website)}
                plain
              />
            </div>
          </li>
        </ol>
      ) : (
        <>
          <p className="text-sm">
            Send it this message. It connects itself, and your browser opens so
            you can sign in.
          </p>
          <CopyLine
            label="the message"
            text={message(name, website, origin)}
            plain
          />
          <details className="text-sm">
            <summary className="w-fit cursor-pointer text-muted-foreground hover:text-foreground">
              Set it up yourself instead
            </summary>
            <div className="mt-3 flex flex-col gap-2">
              {COMMANDS[agent]?.(address).map((command) => (
                <CopyLine key={command} label={command} text={command} />
              )) ?? (
                <>
                  <p>
                    Add a remote MCP server with this address. It signs in
                    through the browser.
                  </p>
                  <CopyLine label="the address" text={address} />
                </>
              )}
            </div>
          </details>
        </>
      )}
      {local && byHand ? (
        <p className="text-[13px] text-warning">
          This address only works on your computer. Claude and ChatGPT on the
          web need the published site.
        </p>
      ) : null}
      <p
        role="status"
        className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-muted-foreground"
      >
        {connected ? (
          <>
            <Check className="size-4 text-success" aria-hidden="true" />
            {connected.name} is connected
          </>
        ) : (
          <>
            <Loader2
              className="size-4 animate-spin motion-reduce:animate-none"
              aria-hidden="true"
            />
            Waiting for it to sign in
          </>
        )}
      </p>
    </div>
  );
}
