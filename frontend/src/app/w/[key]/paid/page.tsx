import { PaidPage } from "@/components/product/PaidPage";

export default async function Page({
  params,
}: {
  params: Promise<{ key: string }>;
}) {
  const { key } = await params;
  return <PaidPage workspaceKey={key} />;
}
