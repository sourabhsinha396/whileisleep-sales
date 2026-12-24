import { Suspense } from "react";

import { ForgotForm } from "@/components/shell/AuthForms";
import { AuthPage } from "@/components/shell/AuthPage";

export default function Page() {
  return (
    <AuthPage>
      <Suspense>
        <ForgotForm />
      </Suspense>
    </AuthPage>
  );
}
