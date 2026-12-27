"use client";

import {
  ListChecks,
  Package,
  PenLine,
  Plus,
  Trash2,
  Users,
} from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { toast } from "sonner";

import { Suggestions } from "@/components/agent/Suggestions";
import { Countries } from "@/components/product/Countries";
import { Field, TextArea } from "@/components/shell/fields";
import { PageHeader } from "@/components/shell/PageHeader";
import { SideTabs } from "@/components/shell/SideTabs";
import { useTab } from "@/components/shell/useTab";
import {
  type Audience,
  type AudienceFields,
  call,
  type Fact,
  type FactKind,
  type Workspace,
  type WorkspaceFields,
} from "@/lib/api";
import { countryName } from "@/lib/countries";
import { useChange, useSaveWorkspace, useWorkspace } from "@/lib/query";

const TABS = ["about", "audiences", "facts", "sender"] as const;
const TITLE = {
  about: ["What you do", "Emails are written from this"],
  audiences: ["Audiences", "The groups of people who buy from you"],
  facts: ["Facts", "Emails may only state numbers that are listed here"],
  sender: [
    "Voice and sender",
    "How your emails and replies sound, and who they come from",
  ],
} as const;

export function ProductPage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  const { data: workspace } = useWorkspace(workspaceKey);
  return (
    <SideTabs
      title="Product"
      value={tab}
      onValueChange={setTab}
      tabs={[
        { value: "about", label: "What you do", icon: Package },
        {
          value: "audiences",
          label: "Audiences",
          icon: Users,
          count: workspace?.audiences.length,
        },
        {
          value: "facts",
          label: "Facts",
          icon: ListChecks,
          count: workspace?.facts.length,
        },
        { value: "sender", label: "Voice and sender", icon: PenLine },
      ]}
    >
      <PageHeader title={TITLE[tab][0]} description={TITLE[tab][1]} />
      <div className="flex w-full max-w-3xl flex-col gap-4 p-4 md:p-6">
        {!workspace ? null : workspace.reading === "reading" ? (
          <p className="text-sm text-muted-foreground">
            We're still reading your website.
          </p>
        ) : tab === "about" ? (
          <Section workspace={workspace}>
            <Field
              label="Name"
              name="name"
              defaultValue={workspace.name}
              maxLength={120}
              required
            />
            <TextArea
              label="What it does, and for whom"
              name="about"
              defaultValue={workspace.about}
              maxLength={2000}
            />
            <Field
              label="Where you sell"
              name="where"
              defaultValue={workspace.where}
              maxLength={300}
              placeholder="Worldwide"
            />
            <Field
              label="Competitors"
              name="competitors"
              defaultValue={workspace.competitors}
              maxLength={300}
            />
          </Section>
        ) : tab === "audiences" ? (
          <>
            <Suggestions workspaceKey={workspace.key} kind="audience" />
            <Audiences workspace={workspace} />
          </>
        ) : tab === "facts" ? (
          <>
            <Suggestions workspaceKey={workspace.key} kind="fact" />
            <Facts workspace={workspace} />
          </>
        ) : (
          <Section workspace={workspace}>
            <Field
              label="Your name, as you sign emails"
              name="sender_name"
              defaultValue={workspace.sender_name}
              maxLength={120}
            />
            <Field
              label="Email address you send from"
              name="sender_email"
              type="email"
              defaultValue={workspace.sender_email}
              maxLength={254}
              placeholder="you@company.com"
            />
            <fieldset>
              <legend className="mb-1.5 text-sm font-medium">
                Open emails in
              </legend>
              <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
                {(
                  [
                    ["device", "Your mail app"],
                    ["gmail", "Gmail, in a new tab"],
                  ] as const
                ).map(([value, label]) => (
                  <label key={value} className="flex items-center gap-2">
                    <input
                      type="radio"
                      name="mail_app"
                      value={value}
                      defaultChecked={workspace.mail_app === value}
                      className="size-4 accent-primary"
                    />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            <Field
              label="Postal address, shown under every email"
              name="postal_address"
              defaultValue={workspace.postal_address}
              maxLength={300}
              placeholder="Company, street, city, country"
            />
            <Field
              label="Tone"
              name="tone"
              defaultValue={workspace.tone}
              maxLength={300}
              placeholder="Friendly and short"
            />
            <Field
              label="Never say"
              name="never_say"
              defaultValue={workspace.never_say}
              maxLength={500}
            />
          </Section>
        )}
      </div>
    </SideTabs>
  );
}

const fieldsOf = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget)) as Record<
    string,
    string
  >;
};

function Section({
  workspace,
  children,
}: {
  workspace: Workspace;
  children: ReactNode;
}) {
  const save = useSaveWorkspace(workspace.key);
  return (
    <form
      className="shadow-card flex flex-col gap-5 rounded-2xl bg-card p-6"
      onSubmit={(event) =>
        save.mutate(fieldsOf(event) as Partial<WorkspaceFields>, {
          onSuccess: () => toast.success("Saved"),
        })
      }
    >
      {children}
      <button
        type="submit"
        disabled={save.isPending}
        className="btn btn-primary self-start"
      >
        Save
      </button>
    </form>
  );
}

function Audiences({ workspace }: { workspace: Workspace }) {
  const [open, setOpen] = useState<number | "new" | null>(null);
  const save = useSaveWorkspace(workspace.key);
  const close = () => {
    setOpen(null);
    // Editing them is as good as saying they're right.
    if (!workspace.audiences_confirmed)
      save.mutate({ audiences_confirmed: true });
  };
  return (
    <>
      {workspace.audiences.map((audience) =>
        open === audience.id ? (
          <AudienceForm
            key={audience.id}
            workspaceKey={workspace.key}
            audience={audience}
            onClose={close}
          />
        ) : (
          <button
            type="button"
            key={audience.id}
            onClick={() => setOpen(audience.id)}
            className="shadow-card rounded-2xl bg-card px-6 py-5 text-left transition-colors hover:bg-muted/50"
          >
            <span className="block font-semibold">{audience.name}</span>
            <span className="mt-1 block text-sm text-muted-foreground">
              {audience.problem || "Add the problem they have"}
            </span>
            <span className="mt-2 block text-[13px] text-muted-foreground">
              {facts(audience)}
            </span>
          </button>
        ),
      )}
      {open === "new" ? (
        <AudienceForm workspaceKey={workspace.key} onClose={close} />
      ) : (
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setOpen("new")}
            className="btn btn-plain"
          >
            <Plus aria-hidden="true" />
            Add an audience
          </button>
          {workspace.audiences_confirmed ||
          !workspace.audiences.length ? null : (
            <button type="button" onClick={close} className="btn btn-primary">
              These look right
            </button>
          )}
        </div>
      )}
    </>
  );
}

const people = ({ size_min: low, size_max: high }: Audience) =>
  low && high
    ? `${low} to ${high} people`
    : low
      ? `${low} people or more`
      : high
        ? `Up to ${high} people`
        : "Any size";

/** Who we look for, in one line. */
const facts = (audience: Audience) =>
  audience.for_work
    ? [
        audience.role || "Anyone who can say yes",
        audience.countries.map(countryName).join(", ") || "Anywhere",
        people(audience),
      ].join(" · ")
    : "Buys it privately, so we don't look for them by email";

const sizeOf = (value: string) => (value ? Number(value) : null);

function AudienceForm({
  workspaceKey,
  audience,
  onClose,
}: {
  workspaceKey: string;
  audience?: Audience;
  onClose: () => void;
}) {
  const path = `/workspaces/${workspaceKey}/audiences`;
  const [forWork, setForWork] = useState(audience?.for_work ?? true);
  const [countries, setCountries] = useState(audience?.countries ?? []);
  const save = useChange(workspaceKey, (fields: AudienceFields) =>
    audience
      ? call("PUT", `${path}/${audience.id}`, fields)
      : call("POST", path, fields),
  );
  const remove = useChange(workspaceKey, () =>
    call("DELETE", `${path}/${audience?.id}`),
  );
  return (
    <form
      className="shadow-card flex flex-col gap-5 rounded-2xl bg-card p-6"
      onSubmit={(event) => {
        const { name, problem, offer, role, not_fit, ...rest } =
          fieldsOf(event);
        let low = sizeOf(rest.size_min);
        let high = sizeOf(rest.size_max);
        if (low && high && low > high) [low, high] = [high, low];
        save.mutate(
          {
            name,
            problem,
            offer,
            role,
            not_fit,
            countries,
            size_min: low,
            size_max: high,
            for_work: forWork,
          },
          { onSuccess: onClose },
        );
      }}
    >
      <Field
        label="Who they are"
        name="name"
        defaultValue={audience?.name}
        maxLength={160}
        placeholder="Engineering managers hiring developers"
        required
        autoFocus
      />
      <TextArea
        label="The problem they have"
        name="problem"
        defaultValue={audience?.problem}
        maxLength={500}
      />
      <TextArea
        label="What you offer them"
        name="offer"
        defaultValue={audience?.offer}
        maxLength={500}
      />
      <fieldset>
        <legend className="mb-1.5 text-sm font-medium">
          What do they buy it for?
        </legend>
        <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
          {[
            [true, "Their work or business"],
            [false, "Themselves, privately"],
          ].map(([value, label]) => (
            <label key={String(value)} className="flex items-center gap-2">
              <input
                type="radio"
                name="for_work"
                checked={forWork === value}
                onChange={() => setForWork(value as boolean)}
                className="size-4 accent-primary"
              />
              {label}
            </label>
          ))}
        </div>
        {forWork ? null : (
          <p className="mt-2 text-[13px] text-muted-foreground">
            We only find people by their work, so we won't look for this group
            by email. Reddit, X and YouTube suit them better.
          </p>
        )}
      </fieldset>
      <Field
        label="Who can say yes to paying for it"
        name="role"
        defaultValue={audience?.role}
        maxLength={160}
        placeholder="Head of engineering"
      />
      <Countries value={countries} onChange={setCountries} />
      <div className="grid gap-5 sm:grid-cols-2">
        <Field
          label="Smallest company, in people"
          name="size_min"
          type="number"
          min={1}
          max={1000000}
          defaultValue={audience?.size_min ?? ""}
          placeholder="Any size"
        />
        <Field
          label="Largest company, in people"
          name="size_max"
          type="number"
          min={1}
          max={1000000}
          defaultValue={audience?.size_max ?? ""}
          placeholder="Any size"
        />
      </div>
      <Field
        label="Who is not a fit"
        name="not_fit"
        defaultValue={audience?.not_fit}
        maxLength={500}
      />
      <div className="flex items-center gap-2">
        <button
          type="submit"
          disabled={save.isPending}
          className="btn btn-primary"
        >
          Save
        </button>
        <button type="button" onClick={onClose} className="btn btn-quiet">
          Cancel
        </button>
        {audience ? (
          <button
            type="button"
            disabled={remove.isPending}
            onClick={() => remove.mutate(undefined, { onSuccess: onClose })}
            className="btn btn-quiet ml-auto"
          >
            <Trash2 aria-hidden="true" />
            Remove
          </button>
        ) : null}
      </div>
    </form>
  );
}

const KINDS: Record<FactKind, string> = {
  pricing: "Pricing",
  capability: "What it does",
  proof: "Proof",
  process: "How it works",
};
const ORIGIN: Record<Fact["origin"], string> = {
  website: "From your website",
  agent: "From your agent",
  person: "From you",
};

function Facts({ workspace }: { workspace: Workspace }) {
  const path = `/workspaces/${workspace.key}/facts`;
  const [open, setOpen] = useState<number | null>(null);
  const save = useChange(
    workspace.key,
    ({ id, ...fields }: { id?: number; kind: string; text: string }) =>
      id ? call("PUT", `${path}/${id}`, fields) : call("POST", path, fields),
  );
  const remove = useChange(workspace.key, (id: number) =>
    call("DELETE", `${path}/${id}`),
  );
  const form = (fact?: Fact) => (
    <form
      className="flex flex-wrap items-center gap-2"
      onSubmit={(event) => {
        const target = event.currentTarget;
        const { kind, text } = fieldsOf(event);
        save.mutate(
          { id: fact?.id, kind, text },
          {
            onSuccess: () => {
              setOpen(null);
              target.reset();
            },
          },
        );
      }}
    >
      <select
        name="kind"
        aria-label="Kind"
        defaultValue={fact?.kind ?? "pricing"}
        className="h-10 rounded-lg border border-input bg-background px-3 text-sm"
      >
        {Object.entries(KINDS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
      <input
        name="text"
        aria-label="Fact"
        defaultValue={fact?.text}
        placeholder="Plans start at $49 a month"
        maxLength={500}
        required
        className="h-10 min-w-48 flex-1 rounded-lg border border-input bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-primary/15"
      />
      <button
        type="submit"
        disabled={save.isPending}
        className="btn btn-primary"
      >
        {fact ? "Save" : "Add"}
      </button>
    </form>
  );
  return (
    <>
      <div className="shadow-card rounded-2xl bg-card p-4">{form()}</div>
      {workspace.facts.length ? (
        <ul className="shadow-card divide-y rounded-2xl bg-card">
          {workspace.facts.map((fact) => (
            <li key={fact.id} className="flex items-center gap-2 px-4 py-2.5">
              {open === fact.id ? (
                <div className="flex-1">{form(fact)}</div>
              ) : (
                <button
                  type="button"
                  onClick={() => setOpen(fact.id)}
                  className="min-w-0 flex-1 rounded-lg px-2 py-1 text-left text-sm hover:bg-muted"
                >
                  {fact.text}
                  <span className="block text-xs text-muted-foreground">
                    {KINDS[fact.kind]} · {ORIGIN[fact.origin]}
                  </span>
                </button>
              )}
              <button
                type="button"
                aria-label={`Remove: ${fact.text}`}
                onClick={() => remove.mutate(fact.id)}
                className="grid size-8 shrink-0 place-items-center rounded-full text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                <Trash2 className="size-4" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </>
  );
}
