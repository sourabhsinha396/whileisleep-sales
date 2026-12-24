"use client";

import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";

import { call } from "@/lib/api";

/** Above the page until they open the link we emailed. */
export function ConfirmBar({ email }: { email: string }) {
  const again = useMutation({
    mutationFn: () => call("POST", "/confirm-email/send"),
    onSuccess: () => toast.success(`Sent to ${email}`),
  });
  return (
    <p className="flex flex-wrap items-center gap-x-3 border-b bg-primary-soft px-5 py-2 text-[13px] lg:h-(--bar) lg:shrink-0 lg:flex-nowrap lg:py-0">
      <span>
        Confirm your email with the link we sent to{" "}
        <span className="font-medium">{email}</span>.
      </span>
      <button
        type="button"
        disabled={again.isPending}
        onClick={() => again.mutate()}
        className="font-semibold text-primary hover:underline disabled:opacity-60"
      >
        Send it again
      </button>
    </p>
  );
}
