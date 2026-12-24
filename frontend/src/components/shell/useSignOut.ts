import { useMutation } from "@tanstack/react-query";

import { call } from "@/lib/api";

export const useSignOut = () =>
  useMutation({
    mutationFn: () => call("POST", "/logout"),
    // A full load, so nothing of theirs stays in memory, and no page still open sends them to log in.
    onSuccess: () => window.location.assign("/"),
  });
