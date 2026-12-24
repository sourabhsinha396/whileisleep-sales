"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BotMessageSquare, Plug } from "lucide-react";
import { toast } from "sonner";

import { Connect } from "@/components/agent/Connect";
import { PageHeader } from "@/components/shell/PageHeader";
import { SideTabs } from "@/components/shell/SideTabs";
import { useTab } from "@/components/shell/useTab";
import { call } from "@/lib/api";
import { useConnections } from "@/lib/query";

const TABS = ["connect", "connected"] as const;

export function AgentPage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  const connections = useConnections();
  return (
    <SideTabs
      title="Agent"
      value={tab}
      onValueChange={setTab}
      tabs={[
        { value: "connect", label: "Connect", icon: Plug },
        {
          value: "connected",
          label: "Connected",
          icon: BotMessageSquare,
          count: connections.data?.length,
        },
      ]}
    >
      <PageHeader
        title={tab === "connect" ? "Connect your agent" : "Connected"}
        description={
          tab === "connect"
            ? "It chooses the companies and writes. We find the person there, and you press send."
            : "What these agents can reach, until you disconnect them"
        }
      />
      <div className="flex w-full max-w-3xl flex-col gap-4 p-4 md:p-6">
        {tab === "connect" ? (
          <section className="shadow-card rounded-2xl bg-card p-6">
            <Connect workspaceKey={workspaceKey} />
          </section>
        ) : (
          <Connected onConnect={() => setTab("connect")} />
        )}
      </div>
    </SideTabs>
  );
}

const day = (iso: string) =>
  new Date(iso).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });

function Connected({ onConnect }: { onConnect: () => void }) {
  const { data } = useConnections();
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: (id: number) => call("DELETE", `/connections/${id}`),
    onSuccess: () => {
      toast.success("Disconnected");
      return client.invalidateQueries({ queryKey: ["connections"] });
    },
  });
  if (!data) return null;
  if (!data.length)
    return (
      <section className="shadow-card flex flex-wrap items-center gap-4 rounded-2xl bg-card p-6">
        <p className="mr-auto text-sm text-muted-foreground">
          No agent is connected yet.
        </p>
        <button type="button" onClick={onConnect} className="btn btn-primary">
          Connect one
        </button>
      </section>
    );
  return (
    <ul className="shadow-card divide-y rounded-2xl bg-card">
      {data.map((connection) => (
        <li key={connection.id} className="flex items-center gap-3 px-6 py-4">
          <p className="min-w-0 flex-1 text-sm">
            <span className="block font-semibold">{connection.name}</span>
            <span className="text-muted-foreground">
              {connection.workspaces.join(", ") || "No products left"}
              {connection.last_used_at
                ? ` · Last used ${day(connection.last_used_at)}`
                : " · Not used yet"}
            </span>
          </p>
          <button
            type="button"
            disabled={remove.isPending}
            onClick={() => remove.mutate(connection.id)}
            aria-label={`Disconnect ${connection.name}`}
            className="btn btn-plain"
          >
            Disconnect
          </button>
        </li>
      ))}
    </ul>
  );
}
