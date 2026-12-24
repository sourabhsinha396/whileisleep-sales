"use client";

import { CreditCard, KeyRound, PanelLeft, ReceiptText } from "lucide-react";

import { BillingTab } from "@/components/product/BillingTab";
import { KeysTab } from "@/components/product/KeysTab";
import { MenuTab } from "@/components/product/MenuTab";
import { PlanCard } from "@/components/product/PlanCard";
import { PageHeader } from "@/components/shell/PageHeader";
import { SideTabs } from "@/components/shell/SideTabs";
import { useTab } from "@/components/shell/useTab";
import { usePlan, useWorkspace } from "@/lib/query";

const TABS = ["plan", "billing", "keys", "menu"] as const;
const TITLES = {
  plan: "Plan",
  billing: "Billing",
  keys: "Your own keys",
  menu: "Menu",
};

export function SettingsPage({ workspaceKey }: { workspaceKey: string }) {
  const [tab, setTab] = useTab(TABS);
  const { data: plan } = usePlan();
  const { data: workspace } = useWorkspace(workspaceKey);
  return (
    <SideTabs
      title="Settings"
      value={tab}
      onValueChange={setTab}
      tabs={[
        { value: "plan", label: "Plan", icon: CreditCard },
        { value: "billing", label: "Billing", icon: ReceiptText },
        { value: "keys", label: "Keys", icon: KeyRound },
        { value: "menu", label: "Menu", icon: PanelLeft },
      ]}
    >
      <PageHeader
        title={TITLES[tab]}
        description={
          tab === "billing"
            ? "What you used, over all your products"
            : tab === "keys"
              ? "What runs on your key is free here, and takes no credits"
              : tab === "menu"
                ? `Turn off what you don't use for ${workspace?.name ?? "this product"}`
                : undefined
        }
      />
      <div className="flex w-full max-w-3xl flex-col gap-4 p-4 md:p-6">
        {tab === "keys" ? (
          <KeysTab />
        ) : tab === "menu" ? (
          workspace ? (
            <MenuTab workspace={workspace} />
          ) : null
        ) : !plan ? null : tab === "plan" ? (
          <PlanCard workspaceKey={workspaceKey} plan={plan} />
        ) : (
          <BillingTab workspaceKey={workspaceKey} plan={plan} />
        )}
      </div>
    </SideTabs>
  );
}
