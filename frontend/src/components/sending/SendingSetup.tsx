"use client";

import { useMutation } from "@tanstack/react-query";
import { CalendarClock, Check, Lock, UserRound } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { type ReactNode, useId, useState } from "react";

import { toast } from "sonner";

import { FormError } from "@/components/shell/fields";
import {
  call,
  type Mailbox,
  type MailboxSettings,
  type Sending,
} from "@/lib/api";
import { useChange } from "@/lib/query";

const POINTS = [
  [UserRound, "From your own address, so answers come to your inbox"],
  [CalendarClock, "A few a day at uneven times, so your account stays safe"],
  [Lock, "We can send, but we can't read your mail"],
] as const;

const PROBLEMS: Record<string, string> = {
  refused:
    "Google didn't give us permission. Try again, and leave the box for sending email ticked.",
  failed: "Google didn't answer. Try again in a minute.",
};

const listed = new Intl.ListFormat("en");
const zone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

export function SendingSetup({
  workspaceKey,
  data,
}: {
  workspaceKey: string;
  data: Sending;
}) {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-5 md:p-8">
      {data.mailbox && data.blocked ? (
        <p className="rounded-xl bg-primary-soft px-4 py-3 text-sm">
          {data.blocked}
        </p>
      ) : null}
      {data.mailbox ? (
        <>
          <Account workspaceKey={workspaceKey} mailbox={data.mailbox} />
          <WhoSends workspaceKey={workspaceKey} mailbox={data.mailbox} />
          <Pace workspaceKey={workspaceKey} mailbox={data.mailbox} />
        </>
      ) : (
        <Connect workspaceKey={workspaceKey} blocked={data.blocked} />
      )}
    </div>
  );
}

function useConnect(workspaceKey: string) {
  return useMutation({
    mutationFn: () =>
      call<{ url: string }>(
        "POST",
        `/workspaces/${workspaceKey}/sending/connect?zone=${encodeURIComponent(zone())}`,
      ),
    // Shown beside the button.
    onError: () => {},
    onSuccess: ({ url }) => window.location.assign(url),
  });
}

function Connect({
  workspaceKey,
  blocked,
}: {
  workspaceKey: string;
  blocked: string;
}) {
  const connect = useConnect(workspaceKey);
  const came = useSearchParams().get("google") ?? "";
  return (
    <Card title="Send from your own email">
      <ul className="flex flex-col gap-3 text-sm">
        {POINTS.map(([Icon, text]) => (
          <li key={text} className="flex items-center gap-3">
            <Icon className="size-4 shrink-0 text-primary" aria-hidden="true" />
            {text}
          </li>
        ))}
      </ul>
      <FormError>{connect.error?.message ?? PROBLEMS[came] ?? null}</FormError>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          disabled={connect.isPending || connect.isSuccess}
          onClick={() => (blocked ? toast(blocked) : connect.mutate())}
          className="btn btn-primary"
        >
          Connect Google
        </button>
        <span className="text-[13px] text-muted-foreground">
          {blocked
            ? "Part of the paid plan. Works with Gmail and Google Workspace."
            : "Works with free Gmail and with Google Workspace"}
        </span>
      </div>
    </Card>
  );
}

function useSettings(workspaceKey: string) {
  return useChange(workspaceKey, (changes: Partial<MailboxSettings>) =>
    call<Sending>(
      "PATCH",
      `/workspaces/${workspaceKey}/sending/mailbox`,
      changes,
    ),
  );
}

interface Props {
  workspaceKey: string;
  mailbox: Mailbox;
}

function Account({ workspaceKey, mailbox }: Props) {
  const change = useSettings(workspaceKey);
  const connect = useConnect(workspaceKey);
  const [leaving, setLeaving] = useState(false);
  const disconnect = useChange(workspaceKey, () =>
    call("DELETE", `/workspaces/${workspaceKey}/sending/mailbox`),
  );
  const lost = mailbox.problem.includes("Connect it again");
  return (
    <Card
      title={mailbox.email}
      about={
        mailbox.paused
          ? mailbox.problem || "Paused. Nothing goes out."
          : mailbox.resting
            ? "Google asked us to slow down, so we go on tomorrow."
            : mailbox.today
              ? `Up to ${mailbox.today} emails today, ${mailbox.today_used} sent or scheduled`
              : "Nothing goes out today"
      }
    >
      {mailbox.records_missing.length ? (
        <p className="rounded-xl bg-primary-soft px-4 py-3 text-sm">
          We couldn't find {listed.format(mailbox.records_missing)} for your
          domain. Without {mailbox.records_missing.length > 1 ? "them" : "it"},
          your emails may land in spam. Your domain's DNS page is where{" "}
          {mailbox.records_missing.length > 1 ? "they go" : "it goes"}, and{" "}
          <a
            href="https://support.google.com/a/answer/33786"
            target="_blank"
            rel="noreferrer"
            className="font-medium text-primary hover:underline"
          >
            Google explains how
          </a>
          .
        </p>
      ) : null}
      <FormError>{connect.error?.message ?? null}</FormError>
      {leaving ? (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="mr-auto">
            Disconnect? Everything scheduled is taken off.
          </span>
          <button
            type="button"
            disabled={disconnect.isPending}
            onClick={() => disconnect.mutate(undefined)}
            className="btn btn-plain"
          >
            Disconnect
          </button>
          <button
            type="button"
            onClick={() => setLeaving(false)}
            className="btn btn-quiet"
          >
            Keep it
          </button>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {lost ? (
            <button
              type="button"
              disabled={connect.isPending}
              onClick={() => connect.mutate()}
              className="btn btn-primary"
            >
              Connect again
            </button>
          ) : (
            <button
              type="button"
              disabled={change.isPending}
              onClick={() => change.mutate({ paused: !mailbox.paused })}
              className={`btn ${mailbox.paused ? "btn-primary" : "btn-plain"}`}
            >
              {mailbox.paused ? "Go on sending" : "Pause"}
            </button>
          )}
          <button
            type="button"
            onClick={() => setLeaving(true)}
            className="btn btn-quiet"
          >
            Disconnect
          </button>
        </div>
      )}
    </Card>
  );
}

function WhoSends({ workspaceKey, mailbox }: Props) {
  const [picked, setPicked] = useState(mailbox.mode);
  const [understood, setUnderstood] = useState(false);
  const change = useChange(
    workspaceKey,
    (body: { mode: Mailbox["mode"]; understood?: boolean }) =>
      call("POST", `/workspaces/${workspaceKey}/sending/mode`, body),
  );
  const on = mailbox.mode === "auto";
  return (
    <Card title="Who decides what goes out">
      <fieldset className="flex flex-col gap-2">
        <legend className="sr-only">Who decides what goes out</legend>
        <Choice
          checked={picked === "ask"}
          onChange={() => {
            setPicked("ask");
            setUnderstood(false);
            if (on) change.mutate({ mode: "ask" });
          }}
          title="I approve each email"
          about="Your agent suggests, and nothing goes out until you say yes."
        />
        <Choice
          checked={picked === "auto"}
          onChange={() => setPicked("auto")}
          title="Autopilot"
          about="What your agent schedules goes out by itself, an hour later at the earliest."
        />
      </fieldset>
      {picked === "auto" ? (
        <div className="flex flex-col gap-4 rounded-xl border border-warning/40 p-4 text-sm leading-relaxed">
          <div>
            <p className="font-semibold text-warning">
              Before you use autopilot
            </p>
            <ul className="mt-2 flex list-disc flex-col gap-1 pl-5">
              <li>
                Emails go to strangers in your name, and nobody reads them
                first. Your agent can get a fact wrong.
              </li>
              <li>
                If people mark them as spam, Google can limit or suspend{" "}
                {mailbox.email}
                {mailbox.personal
                  ? ", with everything else you use it for."
                  : ", and your whole company's email can land in spam."}
              </li>
              <li>
                You are the sender by law. Some countries want permission before
                you write.
              </li>
            </ul>
          </div>
          {on ? (
            <p className="flex items-center gap-2 font-medium text-success">
              <Check className="size-4" aria-hidden="true" />
              Autopilot is on
            </p>
          ) : (
            <>
              <label className="flex items-start gap-2.5">
                <input
                  type="checkbox"
                  checked={understood}
                  onChange={(event) => setUnderstood(event.target.checked)}
                  className="mt-1 accent-primary"
                />
                I understand, and I want my agent to send without asking me
              </label>
              <button
                type="button"
                disabled={!understood || change.isPending}
                onClick={() => change.mutate({ mode: "auto", understood })}
                className="btn btn-primary self-start"
              >
                Turn on autopilot
              </button>
            </>
          )}
        </div>
      ) : null}
    </Card>
  );
}

function Choice({
  checked,
  onChange,
  title,
  about,
}: {
  checked: boolean;
  onChange: () => void;
  title: string;
  about: string;
}) {
  return (
    <label className="flex cursor-pointer items-start gap-3 rounded-xl border p-4 has-checked:border-primary has-checked:bg-primary-soft">
      <input
        type="radio"
        name="mode"
        checked={checked}
        onChange={onChange}
        className="mt-1 accent-primary"
      />
      <span>
        <span className="block text-sm font-semibold">{title}</span>
        <span className="block text-[13px] text-muted-foreground">{about}</span>
      </span>
    </label>
  );
}

const SELECT =
  "h-10 rounded-lg border border-input bg-background px-3 text-sm outline-none focus:border-primary";
const hourName = (hour: number) =>
  hour === 24
    ? "midnight"
    : new Date(2026, 0, 1, hour).toLocaleTimeString(undefined, {
        hour: "numeric",
        minute: "2-digit",
      });

function Pace({ workspaceKey, mailbox }: Props) {
  const change = useSettings(workspaceKey);
  const [limit, setLimit] = useState(mailbox.daily_limit);
  const id = useId();
  const zones = [
    ...new Set([mailbox.timezone, ...Intl.supportedValuesOf("timeZone")]),
  ];
  const saveLimit = () => {
    if (limit !== mailbox.daily_limit) change.mutate({ daily_limit: limit });
  };
  const hours = (name: "from_hour" | "to_hour", label: string) => (
    <select
      aria-label={label}
      value={mailbox[name]}
      disabled={change.isPending}
      onChange={(event) =>
        change.mutate({ [name]: Number(event.target.value) })
      }
      className={SELECT}
    >
      {Array.from({ length: 25 }, (_, hour) => hour)
        .filter((hour) =>
          name === "from_hour"
            ? hour <= mailbox.to_hour - 2
            : hour >= mailbox.from_hour + 2,
        )
        .map((hour) => (
          <option key={hour} value={hour}>
            {hourName(hour)}
          </option>
        ))}
    </select>
  );
  return (
    <Card
      title="How many, and when"
      about="We start with a few a day and add a little after each day you send. Times are uneven, like a person's."
    >
      <div>
        <label
          htmlFor={id}
          className="flex justify-between text-sm font-medium"
        >
          At most a day
          <span className="tabular-nums">{limit}</span>
        </label>
        <input
          id={id}
          type="range"
          min={1}
          max={mailbox.most}
          value={limit}
          onChange={(event) => setLimit(Number(event.target.value))}
          onPointerUp={saveLimit}
          onKeyUp={saveLimit}
          onBlur={saveLimit}
          className="mt-2 w-full accent-primary"
        />
      </div>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        Between {hours("from_hour", "From")} and {hours("to_hour", "Until")} in
        <select
          aria-label="Time zone"
          value={mailbox.timezone}
          disabled={change.isPending}
          onChange={(event) => change.mutate({ timezone: event.target.value })}
          className={`${SELECT} max-w-full`}
        >
          {zones.map((name) => (
            <option key={name} value={name}>
              {name.replaceAll("_", " ")}
            </option>
          ))}
        </select>
      </div>
      <label className="flex items-center gap-2.5 text-sm">
        <input
          type="checkbox"
          checked={mailbox.weekends}
          disabled={change.isPending}
          onChange={(event) =>
            change.mutate({ weekends: event.target.checked })
          }
          className="accent-primary"
        />
        On weekends too
      </label>
    </Card>
  );
}

function Card({
  title,
  about,
  children,
}: {
  title: string;
  about?: string;
  children: ReactNode;
}) {
  return (
    <section className="shadow-card flex flex-col gap-5 rounded-2xl bg-card p-6">
      <div>
        <h2 className="font-semibold">{title}</h2>
        {about ? (
          <p className="mt-1 text-sm text-muted-foreground">{about}</p>
        ) : null}
      </div>
      {children}
    </section>
  );
}
