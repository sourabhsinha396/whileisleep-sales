import { StartPage } from "@/components/start/StartPage";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  // A new workspace starts from nothing typed or selected in the last one.
  return <StartPage key={key} workspaceKey={key} />;
}
