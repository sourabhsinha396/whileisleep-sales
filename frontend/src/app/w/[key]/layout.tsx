import { type ReactNode, Suspense } from "react";

import { AppShell } from "@/components/shell/AppShell";

export default async function WorkspaceLayout({
  params,
  children,
}: {
  params: Promise<{ key: string }>;
  children: ReactNode;
}) {
  const { key } = await params;
  return (
    <Suspense>
      <AppShell workspaceKey={key}>{children}</AppShell>
    </Suspense>
  );
}
