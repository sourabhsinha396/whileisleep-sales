import { Suspense } from "react";

import { ResetForm } from "@/components/shell/AuthForms";
import { AuthPage } from "@/components/shell/AuthPage";

export default function Page() {
  return (
    <AuthPage>
      <Suspense>
        <ResetForm />
      </Suspense>
    </AuthPage>
  );
}
