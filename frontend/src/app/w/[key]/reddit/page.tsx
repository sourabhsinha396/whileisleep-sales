import { RedditPage } from "@/components/reddit/RedditPage";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  // A new workspace starts from nothing typed or selected in the last one.
  return <RedditPage key={key} workspaceKey={key} />;
}
