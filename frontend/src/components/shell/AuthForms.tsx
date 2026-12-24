"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";

import {
  Field,
  FormError,
  FormFooter,
  FormTitle,
  PasswordField,
  SubmitButton,
} from "@/components/shell/fields";
import { call, type Me } from "@/lib/api";

/** Someone letting an agent in goes back to that page. Nowhere else, or a link could send them anywhere. */
export const safeNext = (next: string | null) =>
  next?.startsWith("/connect?") ? next : null;

function useNext() {
  const next = safeNext(useSearchParams().get("next"));
  return { next, query: next ? `?next=${encodeURIComponent(next)}` : "" };
}

function useEnter(extra?: Record<string, string>, page = "today") {
  const { next } = useNext();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const router = useRouter();
  const enter = (path: string) => async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const fields = {
        ...Object.fromEntries(new FormData(event.currentTarget)),
        ...extra,
      };
      const me = await call<Me>("POST", path, fields);
      // Nothing from whoever was signed in before may stay on screen.
      client.clear();
      client.setQueryData(["me"], me);
      router.replace(
        next ??
          (me.workspaces[0] ? `/w/${me.workspaces[0].key}/${page}` : "/app"),
      );
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  };
  return { error, busy, enter };
}

export function SignupForm() {
  const { error, busy, enter } = useEnter(undefined, "start");
  const { query } = useNext();
  const [hasSite, setHasSite] = useState(true);
  return (
    <form onSubmit={enter("/signup")} className="flex flex-col gap-5">
      <FormTitle title="Find your next customers">
        Tell us your website. We'll show you people who may want what you sell.
      </FormTitle>
      {hasSite ? (
        <Field
          label="Your website"
          name="website"
          placeholder="yoursite.com"
          inputMode="url"
          autoCapitalize="none"
          autoComplete="url"
          required
          autoFocus
          aside={
            <button
              type="button"
              onClick={() => setHasSite(false)}
              className="text-[13px] text-muted-foreground hover:text-foreground"
            >
              I don't have one yet
            </button>
          }
        />
      ) : null}
      <Field
        label="Work email"
        name="email"
        type="email"
        autoComplete="email"
        placeholder="you@yoursite.com"
        required
      />
      <PasswordField
        label="Password"
        name="password"
        autoComplete="new-password"
        placeholder="At least 8 characters"
        minLength={8}
        required
      />
      <FormError>{error}</FormError>
      <SubmitButton busy={busy}>Create account</SubmitButton>
      <p className="text-center text-xs text-muted-foreground [&_a]:underline">
        By signing up you agree to our <Link href="/terms">terms</Link> and{" "}
        <Link href="/privacy">privacy policy</Link>.
      </p>
      <FormFooter>
        Already have an account? <Link href={`/login${query}`}>Log in</Link>
      </FormFooter>
    </form>
  );
}

export function LoginForm() {
  const { error, busy, enter } = useEnter();
  const { query } = useNext();
  return (
    <form onSubmit={enter("/login")} className="flex flex-col gap-5">
      <FormTitle title="Welcome back" />
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        required
        autoFocus
      />
      <PasswordField
        label="Password"
        name="password"
        autoComplete="current-password"
        required
        aside={
          <Link
            href="/forgot-password"
            className="text-[13px] text-muted-foreground hover:text-foreground"
          >
            Forgot it?
          </Link>
        }
      />
      <FormError>{error}</FormError>
      <SubmitButton busy={busy}>Log in</SubmitButton>
      <FormFooter>
        New here? <Link href={`/signup${query}`}>Create an account</Link>
      </FormFooter>
    </form>
  );
}

export function ForgotForm() {
  const [sentTo, setSentTo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (sentTo)
    return (
      <div className="flex flex-col gap-5">
        <FormTitle title="Check your email">
          If {sentTo} has an account, a link is on its way. It works for an
          hour.
        </FormTitle>
        <FormFooter>
          <Link href="/login">Back to log in</Link>
        </FormFooter>
      </div>
    );
  return (
    <form
      className="flex flex-col gap-5"
      onSubmit={async (event) => {
        event.preventDefault();
        const email = String(new FormData(event.currentTarget).get("email"));
        setBusy(true);
        setError(null);
        try {
          await call("POST", "/forgot-password", { email });
          setSentTo(email);
        } catch (problem) {
          setError((problem as Error).message);
        }
        setBusy(false);
      }}
    >
      <FormTitle title="Forgot your password?">
        We'll email you a link to choose a new one.
      </FormTitle>
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        required
        autoFocus
      />
      <FormError>{error}</FormError>
      <SubmitButton busy={busy}>Email me a link</SubmitButton>
      <FormFooter>
        <Link href="/login">Back to log in</Link>
      </FormFooter>
    </form>
  );
}

export function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const { error, busy, enter } = useEnter({ token });
  return (
    <form onSubmit={enter("/reset-password")} className="flex flex-col gap-5">
      <FormTitle title="Choose a new password">
        This logs you out everywhere else and disconnects your agents, in case
        someone got in.
      </FormTitle>
      <PasswordField
        label="New password"
        name="password"
        autoComplete="new-password"
        placeholder="At least 8 characters"
        minLength={8}
        required
        autoFocus
      />
      <FormError>{error}</FormError>
      <SubmitButton busy={busy}>Save and log in</SubmitButton>
      <FormFooter>
        <Link href="/forgot-password">Ask for a new link</Link>
      </FormFooter>
    </form>
  );
}

export function ConfirmEmail() {
  const token = useSearchParams().get("token") ?? "";
  const client = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  useEffect(() => {
    call("POST", "/confirm-email", { token })
      .then(() => {
        setDone(true);
        client.invalidateQueries({ queryKey: ["me"] });
      })
      .catch((problem: Error) => setError(problem.message));
  }, [token, client]);
  return (
    <div className="flex flex-col gap-5">
      <FormTitle
        title={
          done
            ? "Your email is confirmed"
            : error
              ? "That didn't work"
              : "Confirming your email"
        }
      />
      <FormError>{error}</FormError>
      {done || error ? (
        <Link href="/app" className="btn btn-primary h-11! self-start px-5!">
          Open the app
        </Link>
      ) : null}
    </div>
  );
}
