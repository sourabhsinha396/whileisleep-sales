import { Suspense } from "react";

import { ConfirmEmail } from "@/components/shell/AuthForms";
import { AuthPage } from "@/components/shell/AuthPage";

export default function Page() {
  return (
    <AuthPage>
      <Suspense>
        <ConfirmEmail />
      </Suspense>
    </AuthPage>
  );
}
