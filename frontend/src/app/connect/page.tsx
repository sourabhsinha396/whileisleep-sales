import { Suspense } from "react";

import { ConnectPage } from "@/components/agent/ConnectPage";

export default function Page() {
  return (
    <Suspense>
      <ConnectPage />
    </Suspense>
  );
}
