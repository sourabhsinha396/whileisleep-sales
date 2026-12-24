import { TodayPage } from "@/components/outreach/TodayPage";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  // A new workspace starts from nothing typed or selected in the last one.
  return <TodayPage key={key} workspaceKey={key} />;
}
