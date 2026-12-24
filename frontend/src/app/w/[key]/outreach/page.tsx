import { OutreachPage } from "@/components/outreach/OutreachPage";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  // A new workspace starts from nothing typed or selected in the last one.
  return <OutreachPage key={key} workspaceKey={key} />;
}
