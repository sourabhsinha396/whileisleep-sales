import { Suspense } from "react";

import { LoginForm } from "@/components/shell/AuthForms";
import { AuthPage } from "@/components/shell/AuthPage";

export default function LoginPage() {
  return (
    <AuthPage>
      <Suspense>
        <LoginForm />
      </Suspense>
    </AuthPage>
  );
}
