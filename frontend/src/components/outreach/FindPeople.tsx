"use client";

import { ChevronDown, Loader2, Users } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { type Audience, call, type Outreach } from "@/lib/api";
import { useChange } from "@/lib/query";

/** Looks for more people: those most likely to say yes, or in an audience they pick. */
export function FindPeople({
  workspaceKey,
  data,
  audiences,
}: {
  workspaceKey: string;
  data: Outreach | undefined;
  audiences: Audience[];
}) {
  const find = useChange(workspaceKey, (audience: number | null) =>
    call("POST", `/workspaces/${workspaceKey}/outreach/people`, { audience }),
  );
  if (!data) return null;
  const busy = data.finding_people || find.isPending;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        disabled={busy || Boolean(data.people_blocked)}
        title={data.people_blocked || undefined}
        className="btn btn-plain"
      >
        {busy ? (
          <Loader2 className="animate-spin" aria-hidden="true" />
        ) : (
          <Users aria-hidden="true" />
        )}
        {busy ? "Finding people" : "Find people"}
        {busy ? null : <ChevronDown aria-hidden="true" />}
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-64 rounded-xl">
        <DropdownMenuItem onClick={() => find.mutate(null)}>
          Whoever is most likely to buy
        </DropdownMenuItem>
        {audiences.map(({ id, name }) => (
          <DropdownMenuItem key={id} onClick={() => find.mutate(id)}>
            {name}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
