import { PaidPage } from "@/components/product/PaidPage";

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ key: string }>;
  searchParams: Promise<{ plan?: string }>;
}) {
  const { key } = await params;
  const { plan } = await searchParams;
  return (
    <PaidPage workspaceKey={key} wanted={plan === "pro" ? "pro" : "starter"} />
  );
}
