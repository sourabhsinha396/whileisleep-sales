"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ExternalLink } from "lucide-react";
import { useId, useState } from "react";
import { toast } from "sonner";

import { FormError } from "@/components/shell/fields";
import { type ApiKey, call, type Service } from "@/lib/api";
import { useMe } from "@/lib/query";

/** In the order people need them. `ai`: we choose and write with AI for it. */
export const SERVICES: {
  service: Service;
  name: string;
  runs: string;
  link: string;
  ai?: boolean;
}[] = [
  {
    service: "icypeas",
    name: "Icypeas",
    runs: "Who works at a company, and their work email",
    link: "https://app.icypeas.com",
  },
  {
    service: "reoon",
    name: "Reoon",
    runs: "Checks that an address exists",
    link: "https://emailverifier.reoon.com",
  },
  {
    service: "openrouter",
    name: "OpenRouter",
    runs: "The AI that chooses and writes",
    link: "https://openrouter.ai/keys",
  },
  {
    service: "youtube",
    name: "Google Cloud",
    runs: "YouTube searches, with the YouTube Data API turned on",
    link: "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
    ai: true,
  },
  {
    service: "apify",
    name: "Apify",
    runs: "Reddit posts",
    link: "https://console.apify.com/settings/integrations",
    ai: true,
  },
  {
    service: "x",
    name: "X",
    runs: "Posts on X, with your app's Bearer Token",
    link: "https://developer.x.com",
    ai: true,
  },
];

export function KeysTab() {
  const { data: me } = useMe();
  const { data: keys } = useQuery({
    queryKey: ["keys"],
    queryFn: () => call<ApiKey[]>("GET", "/keys"),
  });
  if (!keys) return null;
  const find = (service: Service) =>
    keys.find((key) => key.service === service);
  const needsAi = !me?.paid && !find("openrouter")?.ending;
  return (
    <section className="shadow-card rounded-2xl bg-card">
      <ul className="divide-y">
        {SERVICES.map((row) => (
          <KeyRow
            key={row.service}
            {...row}
            ending={find(row.service)?.ending ?? ""}
            limit={find(row.service)?.daily_limit ?? 20}
            used={find(row.service)?.used_today ?? 0}
            needsAi={Boolean(row.ai && needsAi)}
          />
        ))}
      </ul>
    </section>
  );
}

function KeyRow({
  service,
  name,
  runs,
  link,
  ending,
  limit,
  used,
  needsAi,
}: (typeof SERVICES)[number] & {
  ending: string;
  limit: number;
  used: number;
  needsAi: boolean;
}) {
  const id = useId();
  const [adding, setAdding] = useState(false);
  const [changing, setChanging] = useState(false);
  const client = useQueryClient();
  // What a key opens is spread over the pages, so everything loads again.
  const saved = (keys: ApiKey[]) => {
    client.setQueryData(["keys"], keys);
    client.invalidateQueries({
      predicate: (query) => query.queryKey[0] !== "keys",
    });
  };
  const save = useMutation({
    mutationFn: (fields: { value: string; daily_limit: number }) =>
      call<ApiKey[]>("PUT", `/keys/${service}`, fields),
    // Shown under the field.
    onError: () => {},
    onSuccess: (keys) => {
      saved(keys);
      setAdding(false);
      toast.success(`Your ${name} key works and is saved`);
    },
  });
  const change = useMutation({
    mutationFn: (daily_limit: number) =>
      call<ApiKey[]>("PATCH", `/keys/${service}`, { daily_limit }),
    onSuccess: (keys) => {
      saved(keys);
      setChanging(false);
      toast.success("Saved");
    },
  });
  const remove = useMutation({
    mutationFn: () => call<ApiKey[]>("DELETE", `/keys/${service}`),
    onSuccess: saved,
  });
  return (
    <li className="flex flex-col gap-3 px-5 py-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 text-sm">
          <p className="flex items-center gap-2 font-medium">
            {name}
            {ending ? (
              <span className="flex items-center gap-1 rounded-full bg-success-soft px-2 py-0.5 text-xs font-medium text-success">
                <Check className="size-3" aria-hidden="true" />
                {`Ends in ${ending}`}
              </span>
            ) : null}
          </p>
          <p className="mt-0.5 text-muted-foreground">{runs}</p>
          {ending && !changing ? (
            <p className="mt-0.5 text-muted-foreground">
              {`${used.toLocaleString()} of ${limit.toLocaleString()} requests today · `}
              <button
                type="button"
                onClick={() => setChanging(true)}
                aria-label={`Change the daily limit of your ${name} key`}
                className="text-primary hover:underline"
              >
                Change limit
              </button>
            </p>
          ) : null}
          {ending && needsAi ? (
            <p className="mt-0.5 text-warning">
              On the free plan this also needs your OpenRouter key.
            </p>
          ) : null}
        </div>
        {ending ? (
          <button
            type="button"
            disabled={remove.isPending}
            onClick={() => remove.mutate()}
            aria-label={`Remove your ${name} key`}
            className="btn btn-quiet"
          >
            Remove
          </button>
        ) : adding ? null : (
          <>
            <a
              href={link}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-[13px] text-primary hover:underline"
            >
              Get one
              <ExternalLink className="size-3" aria-hidden="true" />
            </a>
            <button
              type="button"
              onClick={() => setAdding(true)}
              aria-label={`Add your ${name} key`}
              className="btn btn-plain"
            >
              Add key
            </button>
          </>
        )}
      </div>
      {changing && ending ? (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            change.mutate(Number(data.get("limit")));
          }}
        >
          <LimitField limit={limit} />
          <button
            type="submit"
            disabled={change.isPending}
            className="btn btn-primary"
          >
            Save
          </button>
          <button
            type="button"
            onClick={() => setChanging(false)}
            className="btn btn-quiet"
          >
            Cancel
          </button>
        </form>
      ) : null}
      {adding && !ending ? (
        <form
          className="flex flex-col gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            save.mutate({
              value: String(data.get("value")),
              daily_limit: Number(data.get("limit")),
            });
          }}
        >
          <div className="flex flex-wrap gap-2">
            <label htmlFor={id} className="sr-only">
              {`Your ${name} key`}
            </label>
            <input
              id={id}
              name="value"
              type="password"
              autoComplete="off"
              minLength={8}
              maxLength={300}
              required
              // biome-ignore lint/a11y/noAutofocus: they just asked for this field.
              autoFocus
              placeholder="Paste your key"
              className="h-10 min-w-0 flex-1 rounded-lg border border-input bg-background px-3 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-primary/15"
            />
            <button
              type="submit"
              disabled={save.isPending}
              className="btn btn-primary"
            >
              {save.isPending ? "Checking" : "Check and save"}
            </button>
            <button
              type="button"
              onClick={() => setAdding(false)}
              className="btn btn-quiet"
            >
              Cancel
            </button>
          </div>
          <LimitField limit={limit} />
          <FormError>{save.error?.message ?? null}</FormError>
        </form>
      ) : null}
    </li>
  );
}

/** Keeps an agent from using up what they pay the service for. */
function LimitField({ limit }: { limit: number }) {
  const id = useId();
  return (
    <div className="flex items-center gap-2 text-sm">
      <label htmlFor={id} className="text-muted-foreground">
        Most requests a day
      </label>
      <input
        id={id}
        name="limit"
        type="number"
        min={1}
        max={100000}
        required
        defaultValue={limit}
        className="h-10 w-28 rounded-lg border border-input bg-background px-3 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-primary/15"
      />
    </div>
  );
}
