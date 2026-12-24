"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { FormError, FormTitle } from "@/components/shell/fields";
import { LogoMark } from "@/components/shell/LogoMark";
import { ApiError, call, type Me } from "@/lib/api";
import { useMe } from "@/lib/query";

const CAN = [
  "Read your product page and the people in your list",
  "Add people, write drafts and record what happened",
  "Suggest changes to your product page, for you to accept",
];

/** Where someone lets an agent in. The app that sent them here is a stranger until they say yes. */
export function ConnectPage() {
  const search = useSearchParams();
  const router = useRouter();
  const me = useMe();
  const asked = Object.fromEntries(search);
  const app = useQuery({
    queryKey: ["connect", search.toString()],
    queryFn: () =>
      call<{ name: string; goes_to: string }>("POST", "/connect/check", asked),
    staleTime: Number.POSITIVE_INFINITY,
  });
  const signedOut = me.error instanceof ApiError && me.error.status === 401;
  useEffect(() => {
    if (signedOut)
      router.replace(`/login?next=${encodeURIComponent(`/connect?${search}`)}`);
  }, [signedOut, router, search]);

  return (
    <main className="app grid min-h-0 flex-1 place-items-center overflow-y-auto p-4">
      <div className="shadow-card w-full max-w-md rounded-3xl bg-card p-7 sm:p-8">
        <LogoMark className="mb-6 size-10" />
        {app.error ? (
          <FormTitle title="This can't be connected">
            {app.error.message}
          </FormTitle>
        ) : app.data && me.data ? (
          <Ask
            app={app.data}
            me={me.data}
            asked={asked}
            onAnswer={(url) => window.location.assign(url)}
          />
        ) : (
          <p className="text-sm text-muted-foreground">One moment</p>
        )}
      </div>
    </main>
  );
}

export function Ask({
  app,
  me,
  asked,
  onAnswer,
}: {
  app: { name: string; goes_to: string };
  me: Me;
  asked: Record<string, string>;
  onAnswer: (url: string) => void;
}) {
  const [keys, setKeys] = useState(me.workspaces.map((w) => w.key));
  const answer = useMutation({
    mutationFn: (allow: boolean) =>
      call<{ url: string }>("POST", `/connect/${allow ? "allow" : "deny"}`, {
        ...asked,
        ...(allow ? { workspaces: keys } : {}),
      }),
    // Shown above the buttons.
    onError: () => {},
    onSuccess: ({ url }) => onAnswer(url),
  });
  const busy = answer.isPending || answer.isSuccess;
  return (
    <div className="flex flex-col gap-6">
      <FormTitle title={`Let ${app.name} work on your sales?`}>
        You're signed in as {me.email}. The answer goes to{" "}
        <strong className="font-semibold text-foreground">{app.goes_to}</strong>
        . Only continue if you started this.
      </FormTitle>
      <ul className="flex flex-col gap-2.5 text-sm">
        {CAN.map((line) => (
          <li key={line} className="flex gap-2.5">
            <Check
              className="mt-0.5 size-4 shrink-0 text-success"
              aria-hidden="true"
            />
            {line}
          </li>
        ))}
        <li className="flex gap-2.5">
          <X
            className="mt-0.5 size-4 shrink-0 text-muted-foreground"
            aria-hidden="true"
          />
          It can't see your password and keys, or send email unless you turn on
          autopilot
        </li>
      </ul>
      <fieldset className="flex flex-col gap-1">
        <legend className="mb-2 text-sm font-semibold">For</legend>
        {me.workspaces.map((workspace) => (
          <label
            key={workspace.key}
            className="flex cursor-pointer items-center gap-3 rounded-xl px-3 py-2.5 text-sm hover:bg-muted"
          >
            <input
              type="checkbox"
              className="size-4 accent-[var(--brand)]"
              checked={keys.includes(workspace.key)}
              onChange={(event) =>
                setKeys(
                  event.target.checked
                    ? [...keys, workspace.key]
                    : keys.filter((key) => key !== workspace.key),
                )
              }
            />
            {workspace.name}
          </label>
        ))}
      </fieldset>
      <FormError>{answer.error?.message ?? null}</FormError>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={busy || !keys.length}
          onClick={() => answer.mutate(true)}
          className="btn btn-primary h-11! flex-1"
        >
          Allow
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => answer.mutate(false)}
          className="btn btn-plain h-11! flex-1"
        >
          Don't allow
        </button>
      </div>
    </div>
  );
}
