"use client";

import { useState } from "react";
import { toast } from "sonner";

import { Suggestions } from "@/components/agent/Suggestions";
import { TextArea } from "@/components/shell/fields";
import { useSaveWorkspace, useWorkspace } from "@/lib/query";

/** What they want their own agent to do for this product. */
export function Instructions({ workspaceKey }: { workspaceKey: string }) {
  const { data: workspace } = useWorkspace(workspaceKey);
  const save = useSaveWorkspace(workspaceKey);
  // Null until they type, so that an accepted suggestion shows up here.
  const [text, setText] = useState<string | null>(null);
  if (!workspace) return null;
  return (
    <>
      <Suggestions
        workspaceKey={workspaceKey}
        kind="instruction"
        // Saving would undo one that was added while they were typing.
        disabled={text !== null}
      />
      <form
        className="shadow-card flex flex-col gap-5 rounded-2xl bg-card p-6"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(
            { agent_instructions: text ?? workspace.agent_instructions },
            {
              onSuccess: () => {
                setText(null);
                toast.success("Saved");
              },
            },
          );
        }}
      >
        <TextArea
          label={`For ${workspace.name}`}
          value={text ?? workspace.agent_instructions}
          onChange={(event) => setText(event.target.value)}
          readOnly={save.isPending}
          maxLength={2000}
          className="min-h-44"
          placeholder="Look at careers pages and job posts first. Write to the person who is hiring. If they have no address of their own, use careers@ before support@."
        />
        <button
          type="submit"
          disabled={save.isPending}
          className="btn btn-primary self-start"
        >
          Save
        </button>
      </form>
    </>
  );
}
