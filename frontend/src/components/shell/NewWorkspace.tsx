"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { Field, FormError, SubmitButton } from "@/components/shell/fields";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { call, type Workspace } from "@/lib/api";

export function WorkspaceForm({
  action,
  onAdded,
}: {
  action: string;
  onAdded?: () => void;
}) {
  const client = useQueryClient();
  const router = useRouter();
  const create = useMutation({
    mutationFn: (website: string) =>
      call<Workspace>("POST", "/workspaces", { website }),
    onError: () => {},
    onSuccess: (workspace) => {
      onAdded?.();
      router.push(`/w/${workspace.key}/start`);
      // Not waited for: the page that asks for a first product would move on by itself.
      client.invalidateQueries({ queryKey: ["me"] });
    },
  });
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        create.mutate(String(data.get("website")));
      }}
    >
      <Field
        label="Its website"
        name="website"
        placeholder="yoursite.com"
        autoFocus
        autoCapitalize="none"
        required
      />
      <FormError>{create.error?.message ?? null}</FormError>
      <SubmitButton busy={create.isPending || create.isSuccess}>
        {action}
      </SubmitButton>
    </form>
  );
}

export function NewWorkspace({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogTitle>Add a workspace</DialogTitle>
        <DialogDescription>
          One for each product. It has its own people, emails and settings.
        </DialogDescription>
        <div className="mt-2">
          <WorkspaceForm
            action="Add workspace"
            onAdded={() => onOpenChange(false)}
          />
        </div>
      </DialogContent>
    </Dialog>
  );
}
