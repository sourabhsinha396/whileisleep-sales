import { Suspense } from "react";

import { SignupForm } from "@/components/shell/AuthForms";
import { AuthPage } from "@/components/shell/AuthPage";

export default function SignupPage() {
  return (
    <AuthPage>
      <Suspense>
        <SignupForm />
      </Suspense>
    </AuthPage>
  );
}
