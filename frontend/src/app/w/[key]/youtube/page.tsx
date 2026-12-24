import { YouTubePage } from "@/components/youtube/YouTubePage";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  // A new workspace starts from nothing typed or selected in the last one.
  return <YouTubePage key={key} workspaceKey={key} />;
}
