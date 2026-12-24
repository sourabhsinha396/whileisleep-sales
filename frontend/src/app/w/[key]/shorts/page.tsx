import { ShortsPage } from "@/components/shorts/ShortsPage";
import { company } from "@/lib/company";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  return <ShortsPage workspaceKey={key} email={company().email} />;
}
