"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

import { Field, FormError, SubmitButton } from "@/components/shell/fields";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { call, type Item } from "@/lib/api";
import { useChange } from "@/lib/query";

export function AddPerson({
  workspaceKey,
  onAdded,
  plain,
}: {
  workspaceKey: string;
  onAdded?: () => void;
  plain?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const add = useChange(workspaceKey, (fields: object) =>
    call<Item>("POST", `/workspaces/${workspaceKey}/outreach`, fields),
  );
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        setError(null);
      }}
    >
      <DialogTrigger className={`btn ${plain ? "btn-plain" : "btn-primary"}`}>
        <Plus aria-hidden="true" />
        Add a company
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Add a company</DialogTitle>
        <DialogDescription>
          Give us the website. We'll look for the founder and an address.
        </DialogDescription>
        <form
          className="mt-2 flex flex-col gap-4"
          onSubmit={(event) => {
            event.preventDefault();
            setError(null);
            add.mutate(Object.fromEntries(new FormData(event.currentTarget)), {
              onSuccess: () => {
                setOpen(false);
                onAdded?.();
              },
              onError: (problem) => setError(problem.message),
            });
          }}
        >
          <Field
            label="Website"
            name="website"
            placeholder="theirsite.com"
            autoFocus
            autoCapitalize="none"
            required
          />
          <Field label="Name, if you know it" name="name" maxLength={160} />
          <Field
            label="Email, if you have it"
            name="email"
            type="email"
            maxLength={254}
          />
          <FormError>{error}</FormError>
          <SubmitButton busy={add.isPending}>Add company</SubmitButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
