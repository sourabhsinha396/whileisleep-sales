"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { AuthPage } from "@/components/shell/AuthPage";
import { FormFooter, FormTitle } from "@/components/shell/fields";
import { WorkspaceForm } from "@/components/shell/NewWorkspace";
import { useSignOut } from "@/components/shell/useSignOut";
import { ApiError } from "@/lib/api";
import { useMe } from "@/lib/query";

/** Straight to the first product. Without one, they add it here, or log in as someone else. */
export function Entry() {
  const { data, error, refetch, isFetching } = useMe();
  const router = useRouter();
  const signOut = useSignOut();
  const signedOut = error instanceof ApiError && error.status === 401;
  const first = data?.workspaces[0]?.key;
  useEffect(() => {
    if (signedOut) router.replace("/login");
    else if (first) router.replace(`/w/${first}/today`);
  }, [signedOut, first, router]);

  if (data && !first)
    return (
      <AuthPage>
        <div className="flex flex-col gap-7">
          <FormTitle title="Add your first product">
            You're signed in as {data.email}. There is nothing in this account
            yet.
          </FormTitle>
          <WorkspaceForm action="Add it" />
          <FormFooter>
            Not the right account?{" "}
            <button
              type="button"
              disabled={signOut.isPending}
              onClick={() => signOut.mutate()}
              className="font-semibold text-primary hover:underline"
            >
              Log out
            </button>
          </FormFooter>
        </div>
      </AuthPage>
    );
  return (
    <main className="app grid flex-1 place-items-center p-6 text-sm text-muted-foreground">
      {error && !signedOut ? (
        <div className="flex flex-col items-center gap-4">
          <p role="alert">We couldn't load your account.</p>
          <button
            type="button"
            disabled={isFetching}
            onClick={() => refetch()}
            className="btn btn-plain"
          >
            Try again
          </button>
        </div>
      ) : (
        <p role="status">One moment</p>
      )}
    </main>
  );
}
