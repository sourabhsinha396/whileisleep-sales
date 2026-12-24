"use client";

import {
  QueryClient,
  QueryClientProvider,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { toast } from "sonner";

import {
  type Action,
  ApiError,
  type Connection,
  call,
  type Draft,
  type Item,
  type Me,
  type Outreach,
  type Plan,
  type PlanName,
  type Reddit,
  type Report,
  type Scheduled,
  type Send,
  type Sending,
  type SkipReason,
  type Step,
  type Suggestion,
  type Today,
  type View,
  type Workspace,
  type WorkspaceFields,
  type XPage,
  type YouTube,
} from "./api";
import { whenOf } from "./when";

export function QueryProvider({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 10_000,
            // Asking again won't change a refusal.
            retry: (count, error) =>
              count < 2 && !(error instanceof ApiError && error.status >= 400),
          },
          mutations: { onError: (error) => toast.error(error.message) },
        },
      }),
  );
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => call<Me>("GET", "/me") });

/** As it is at Dodo now, asked again every so often while a payment is on its way. */
export const usePlan = (every: number | false = false) =>
  useQuery({
    queryKey: ["plan"],
    queryFn: async ({ client }) => {
      const plan = await call<Plan>("POST", "/plan/refresh");
      const me = client.getQueryData<Me>(["me"]);
      // It changed: so does the sidebar, and all that said "part of the paid plan".
      if (me && (me.paid !== plan.paid || me.plan !== plan.plan))
        client.invalidateQueries({
          predicate: ({ queryKey }) => queryKey[0] !== "plan",
        });
      return plan;
    },
    refetchInterval: every,
    staleTime: 0,
  });

export const useReport = () =>
  useQuery({
    queryKey: ["usage"],
    queryFn: () => call<Report>("GET", "/usage"),
    // Their agent spends credits too.
    staleTime: 0,
  });

/** Opens a page of the payment service, whose address the server gives. */
export const useGoTo = (path: string) =>
  useMutation({
    mutationFn: (body: { plan: PlanName } | undefined) =>
      call<{ url: string }>("POST", path, body),
    onSuccess: ({ url }) => window.location.assign(url),
  });

export const useConnections = (waiting = false) =>
  useQuery({
    queryKey: ["connections"],
    queryFn: () => call<Connection[]>("GET", "/connections"),
    // Someone who signs in from a terminal sees it here without a reload.
    refetchInterval: (query) =>
      waiting && !query.state.data?.length ? 4000 : false,
  });

export const useSuggestions = (key: string) =>
  useQuery({
    queryKey: ["w", key, "suggestions"],
    queryFn: () => call<Suggestion[]>("GET", `/workspaces/${key}/suggestions`),
  });

export const useWorkspace = (key: string) =>
  useQuery({
    queryKey: ["w", key, "workspace"],
    queryFn: () => call<Workspace>("GET", `/workspaces/${key}`),
    refetchInterval: (query) =>
      query.state.data?.reading === "reading" ? 1500 : false,
  });

export const useSteps = (key: string, watch = false) =>
  useQuery({
    queryKey: ["w", key, "steps"],
    queryFn: () => call<Step[]>("GET", `/workspaces/${key}/steps`),
    // Connecting an agent happens in another program, so we keep looking.
    refetchInterval: (query) =>
      watch && query.state.data?.some((s) => s.key === "agent" && !s.done)
        ? 4000
        : false,
  });

export const useTick = (key: string) =>
  useChange(key, ({ step, done }: { step: string; done: boolean }) =>
    call<Step[]>("PUT", `/workspaces/${key}/steps/${step}`, { done }),
  );

export const useToday = (key: string, reading: boolean) =>
  useQuery({
    // A new key once the reading ends, so the people found show at once.
    queryKey: ["w", key, "today", reading],
    queryFn: () => call<Today>("GET", `/workspaces/${key}/today`),
    enabled: !reading,
    refetchInterval: (query) => (query.state.data?.finding ? 4000 : false),
  });

export const useOutreach = (key: string, view: View) =>
  useQuery({
    queryKey: ["w", key, "outreach", view],
    queryFn: () =>
      call<Outreach>("GET", `/workspaces/${key}/outreach?view=${view}`),
    refetchInterval: (query) =>
      query.state.data?.finding_people ||
      query.state.data?.items.some((item) => item.status === "finding")
        ? 2000
        : false,
  });

export const useYouTube = (key: string) =>
  useQuery({
    queryKey: ["w", key, "youtube"],
    queryFn: () => call<YouTube>("GET", `/workspaces/${key}/youtube`),
    refetchInterval: (query) =>
      query.state.data?.finding || query.state.data?.refreshing ? 2500 : false,
  });

export const useReddit = (key: string) =>
  useQuery({
    queryKey: ["w", key, "reddit"],
    queryFn: () => call<Reddit>("GET", `/workspaces/${key}/reddit`),
    refetchInterval: (query) => (query.state.data?.looking ? 2500 : false),
  });

export const useX = (key: string) =>
  useQuery({
    queryKey: ["w", key, "x"],
    queryFn: () => call<XPage>("GET", `/workspaces/${key}/x`),
    refetchInterval: (query) => (query.state.data?.looking ? 2500 : false),
  });

export const useSending = (key: string) =>
  useQuery({
    queryKey: ["w", key, "sending"],
    queryFn: () => call<Sending>("GET", `/workspaces/${key}/sending`),
    refetchInterval: (query) =>
      query.state.data?.planned?.length ? 60_000 : false,
  });

/** Approves emails exactly as they are on the screen. */
export const useSchedule = (key: string) => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (
      emails: (Pick<Send, "item" | "subject" | "body"> & {
        nobody_answered?: boolean;
      })[],
    ) => call<Scheduled>("POST", `/workspaces/${key}/sending`, { emails }),
    onSuccess: ({ planned, problems, send_at }) => {
      if (planned && send_at)
        toast.success(
          planned === 1
            ? `Goes out ${whenOf(send_at)}`
            : `${planned} emails scheduled, the last one ${whenOf(send_at)}`,
        );
      for (const problem of problems) toast.error(problem);
    },
    // An email that changed meanwhile has to show as it is now.
    onSettled: () => client.invalidateQueries({ queryKey: ["w", key] }),
  });
};

export const useBlocked = (key: string) =>
  useQuery({
    queryKey: ["w", key, "blocked"],
    queryFn: () =>
      call<{ id: number; value: string }[]>(
        "GET",
        `/workspaces/${key}/do-not-contact`,
      ),
  });

/** Changes something in a workspace, then reloads what is on screen from it. */
export function useChange<In, Out>(
  key: string,
  run: (input: In) => Promise<Out>,
) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: run,
    onSuccess: () => client.invalidateQueries({ queryKey: ["w", key] }),
  });
}

export const useSaveWorkspace = (key: string) =>
  useChange(key, (changes: Partial<WorkspaceFields>) =>
    call<Workspace>("PATCH", `/workspaces/${key}`, changes),
  );

export const saveDraft = (key: string, id: number, draft: Draft) =>
  call<Item>("PUT", `/workspaces/${key}/outreach/${id}/draft`, draft);

const DONE: Record<Exclude<Action, "undo">, string> = {
  sent: "Marked as sent",
  followed_up: "Follow-up marked as sent",
  stop: "No more follow-ups",
  connected: "Marked as asked to connect",
  messaged: "Marked as sent on LinkedIn",
  replied: "Marked as replied",
  meeting: "Meeting booked",
  not_interested: "Won't be contacted again",
  skip: "Skipped",
  later: "Back tomorrow",
};

interface OutcomeInput {
  id: number;
  action: Action;
  reason?: SkipReason;
}

/** Records what they did with an item, and offers to take it back. */
export function useOutcome(key: string) {
  const client = useQueryClient();
  const send = ({ id, action, reason }: OutcomeInput) =>
    call<Item>("POST", `/workspaces/${key}/outreach/${id}/outcome`, {
      action,
      reason: reason ?? "",
    });
  const reload = () => client.invalidateQueries({ queryKey: ["w", key] });
  const undo = (id: number) =>
    send({ id, action: "undo" })
      .then(reload)
      .catch((error: Error) => toast.error(error.message));
  const change = useMutation({
    mutationFn: send,
    // Not on mutate(): by then the item, and the button that called this, may be off the screen.
    onSuccess: (_, { id, action }) => {
      if (action !== "undo")
        toast(DONE[action], {
          action: { label: "Undo", onClick: () => undo(id) },
        });
      return reload();
    },
  });
  return {
    pending: change.isPending,
    record: (
      id: number,
      action: Exclude<Action, "undo">,
      reason?: SkipReason,
    ) => change.mutate({ id, action, reason }),
  };
}
