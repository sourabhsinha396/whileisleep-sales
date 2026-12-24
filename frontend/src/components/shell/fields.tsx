"use client";

import { Eye, EyeOff, Loader2 } from "lucide-react";
import { type ComponentProps, type ReactNode, useId, useState } from "react";

import { cn } from "@/lib/utils";

const INPUT =
  "h-11 w-full rounded-lg border border-input bg-background px-3.5 text-sm outline-none transition placeholder:text-muted-foreground/70 focus:border-primary focus:ring-3 focus:ring-primary/15 disabled:opacity-60";

type FieldProps = ComponentProps<"input"> & {
  label: string;
  /** Sits across from the label, such as "Forgot password?". */
  aside?: ReactNode;
};

export function Field({ label, aside, className, ...input }: FieldProps) {
  const id = useId();
  return (
    <div>
      <FieldLabel id={id} label={label} aside={aside} />
      <input id={id} className={cn(INPUT, className)} {...input} />
    </div>
  );
}

export function PasswordField({ label, aside, ...input }: FieldProps) {
  const id = useId();
  const [shown, setShown] = useState(false);
  const Icon = shown ? EyeOff : Eye;
  return (
    <div>
      <FieldLabel id={id} label={label} aside={aside} />
      <div className="relative">
        <input
          id={id}
          {...input}
          type={shown ? "text" : "password"}
          maxLength={128}
          className={cn(INPUT, "pr-11")}
        />
        <button
          type="button"
          aria-label={shown ? "Hide password" : "Show password"}
          onClick={() => setShown(!shown)}
          className="absolute inset-y-0 right-0 grid w-11 place-items-center rounded-lg text-muted-foreground transition hover:text-foreground"
        >
          <Icon className="size-4" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

function FieldLabel({
  id,
  label,
  aside,
}: {
  id: string;
  label: string;
  aside?: ReactNode;
}) {
  return (
    <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      {aside}
    </div>
  );
}

export function FormError({ children }: { children: string | null }) {
  if (!children) return null;
  return (
    <p
      role="alert"
      className="rounded-lg bg-destructive/10 px-3.5 py-2.5 text-sm text-destructive"
    >
      {children}
    </p>
  );
}

export function SubmitButton({
  busy,
  disabled,
  children,
}: {
  busy: boolean;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <button
      type="submit"
      disabled={busy || disabled}
      className="btn btn-primary h-11! w-full disabled:opacity-60"
    >
      {busy ? (
        <Loader2 className="size-4 animate-spin" aria-hidden="true" />
      ) : null}
      {children}
    </button>
  );
}

/** What a form is for, above its fields. */
export function FormTitle({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div>
      <h1 className="text-[26px] leading-tight font-bold tracking-tight">
        {title}
      </h1>
      {children ? (
        <p className="mt-2 text-sm text-muted-foreground">{children}</p>
      ) : null}
    </div>
  );
}

/** The other way in, below the button. */
export function FormFooter({ children }: { children: ReactNode }) {
  return (
    <p className="text-center text-sm text-muted-foreground [&_a]:font-semibold [&_a]:text-primary [&_a:hover]:underline">
      {children}
    </p>
  );
}

export function TextArea({
  label,
  aside,
  className,
  ...input
}: ComponentProps<"textarea"> & { label: string; aside?: ReactNode }) {
  const id = useId();
  return (
    <div>
      <FieldLabel id={id} label={label} aside={aside} />
      <textarea
        id={id}
        className={cn(
          INPUT,
          "field-sizing-content h-auto min-h-22 py-2.5 leading-relaxed",
          className,
        )}
        {...input}
      />
    </div>
  );
}
