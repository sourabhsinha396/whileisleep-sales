"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  BotMessageSquare,
  Check,
  ChevronsUpDown,
  CreditCard,
  ListChecks,
  LogOut,
  Mail,
  MessagesSquare,
  Package,
  Plus,
  Settings,
  SquarePlay,
  Sun,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  type ComponentType,
  type CSSProperties,
  type ReactNode,
  useEffect,
  useState,
} from "react";

import { Avatar } from "@/components/shell/Avatar";
import { ConfirmBar } from "@/components/shell/ConfirmBar";
import { LogoMark } from "@/components/shell/LogoMark";
import { NewWorkspace } from "@/components/shell/NewWorkspace";
import { type Column, ResizeHandle, useWidth } from "@/components/shell/Resize";
import { useSignOut } from "@/components/shell/useSignOut";
import { StartRow } from "@/components/start/StartRow";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLinkItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { XMark } from "@/components/x/XMark";
import { ApiError, type Me } from "@/lib/api";
import { useMe, useWorkspace } from "@/lib/query";
import { ThemeToggle } from "@/lib/theme";
import { cn } from "@/lib/utils";

const MAIN = [
  { label: "Today", page: "today", icon: Sun },
  { label: "Outreach", page: "outreach", icon: Mail },
  { label: "YouTube", page: "youtube", icon: SquarePlay },
  { label: "Reddit", page: "reddit", icon: MessagesSquare },
  { label: "X", page: "x", icon: XMark },
];
const BELOW = [
  { label: "My product", page: "product", icon: Package },
  { label: "Connect Agent", page: "agent", icon: BotMessageSquare },
  { label: "Settings", page: "settings", icon: Settings },
];

const MENU: Column = {
  name: "menu",
  label: "Width of the menu",
  start: 256,
  min: 208,
  max: 360,
};

/** The menu on the grey ground, and the page on a sheet beside it. */
export function AppShell({
  workspaceKey,
  children,
}: {
  workspaceKey: string;
  children: ReactNode;
}) {
  const width = useWidth(MENU);
  const me = useMe();
  const workspace = useWorkspace(workspaceKey);
  const router = useRouter();
  const pathname = usePathname();

  const refused = [me.error, workspace.error].find(
    (error) => error instanceof ApiError,
  ) as ApiError | undefined;
  useEffect(() => {
    if (refused?.status === 401) router.replace("/login");
    if (refused?.status === 404) router.replace("/app");
  }, [refused, router]);

  // Reading the website, or the Product page, may have renamed it.
  const client = useQueryClient();
  const name = workspace.data?.name;
  useEffect(() => {
    if (name) client.invalidateQueries({ queryKey: ["me"] });
  }, [name, client]);

  const link = (item: {
    label: string;
    page: string;
    icon: ComponentType<{ className?: string }>;
  }) => {
    const href = `/w/${workspaceKey}/${item.page}`;
    const current = pathname === href;
    return (
      <Link
        key={item.page}
        href={href}
        aria-current={current ? "page" : undefined}
        className={cn(
          "flex h-10 shrink-0 items-center gap-3 rounded-[10px] px-3 text-[14.5px] transition-colors",
          current
            ? "shadow-card bg-card font-semibold"
            : "text-muted-foreground hover:bg-foreground/5 hover:text-foreground",
        )}
      >
        <item.icon
          className={cn("size-[18px] shrink-0", current && "text-primary")}
          aria-hidden="true"
        />
        {item.label}
      </Link>
    );
  };

  return (
    <div className="app flex min-h-0 flex-1 flex-col md:flex-row">
      <div
        style={{ "--menu": `${width}px` } as CSSProperties}
        className="flex shrink-0 flex-col px-3 pt-3 md:w-(--menu) md:overflow-y-auto md:pt-4 md:pb-3"
      >
        <div className="flex items-center justify-between px-2 pb-3 md:pb-5">
          <span className="inline-flex items-center gap-2.5 text-[17px] leading-none font-bold tracking-tight">
            <LogoMark className="size-8" />
            whileisleep
          </span>
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <div className="md:hidden">
              <AccountMenu me={me.data} current={workspaceKey} compact />
            </div>
          </div>
        </div>

        <WorkspaceMenu me={me.data} current={workspaceKey} />

        <nav
          aria-label="Main"
          className="flex gap-0.5 overflow-x-auto p-px pb-2 [scrollbar-width:none] md:mt-5 md:flex-1 md:flex-col md:overflow-visible md:pb-0"
        >
          {MAIN.filter(
            (item) =>
              !(workspace.data?.hidden_pages as string[] | undefined)?.includes(
                item.page,
              ),
          ).map(link)}
          <div className="flex gap-0.5 md:mt-auto md:flex-col md:pt-6">
            {BELOW.map(link)}
          </div>
        </nav>

        <div className="hidden flex-col gap-2 pt-3 md:flex">
          {workspace.data?.reading === "done" ? (
            <StartRow workspaceKey={workspaceKey} />
          ) : null}
          <AccountMenu me={me.data} current={workspaceKey} />
        </div>
      </div>

      <ResizeHandle column={MENU} className="hidden md:block" />

      <main
        className={cn(
          "shadow-card mx-2 mb-2 flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto rounded-2xl bg-[var(--sheet)] md:mt-2 md:ml-0",
          // Taken off the height of what stays in place below the bar.
          me.data?.confirm_email && "[--bar:36px]",
        )}
      >
        {me.data?.confirm_email ? <ConfirmBar email={me.data.email} /> : null}
        {workspace.isError && !refused?.status ? (
          <p className="m-auto p-6 text-sm text-muted-foreground">
            We couldn't load this. Reload the page to try again.
          </p>
        ) : (
          children
        )}
      </main>
    </div>
  );
}

function SquareMark({ name, small }: { name: string; small?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "grid shrink-0 place-items-center bg-primary-soft font-bold text-primary",
        small ? "size-6 rounded-md text-[11px]" : "size-9 rounded-lg text-sm",
      )}
    >
      {name.charAt(0).toUpperCase()}
    </span>
  );
}

function WorkspaceMenu({ me, current }: { me?: Me; current: string }) {
  const [adding, setAdding] = useState(false);
  const workspace = me?.workspaces.find((w) => w.key === current);
  const name = workspace?.name ?? "";
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          aria-label={`${name}, switch workspace`}
          className="shadow-card mb-2 w-full gap-3 rounded-xl bg-card px-2.5 py-2 text-left md:mb-0"
        >
          <SquareMark name={name} />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold">
              {name || "\u00a0"}
            </span>
            <span className="block truncate text-xs text-muted-foreground">
              {workspace?.website || "Workspace"}
            </span>
          </span>
          <ChevronsUpDown
            className="size-4 shrink-0 text-muted-foreground"
            aria-hidden="true"
          />
        </DropdownMenuTrigger>
        <DropdownMenuContent
          align="start"
          className="w-[var(--anchor-width)] rounded-xl"
        >
          {me?.workspaces.map((w) => (
            <DropdownMenuLinkItem
              key={w.key}
              render={<Link href={`/w/${w.key}/today`} />}
            >
              <SquareMark name={w.name} small />
              <span className="min-w-0 flex-1 truncate">{w.name}</span>
              {w.key === current ? (
                <Check className="text-primary" aria-label="Current" />
              ) : null}
            </DropdownMenuLinkItem>
          ))}
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={() => setAdding(true)}>
            <Plus aria-hidden="true" />
            Add a workspace
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <NewWorkspace open={adding} onOpenChange={setAdding} />
    </>
  );
}

function AccountMenu({
  me,
  current,
  compact,
}: {
  me?: Me;
  current: string;
  compact?: boolean;
}) {
  const signOut = useSignOut();
  const name = me?.name || me?.email || "You";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label="Open account menu"
        className={cn(
          "text-left transition-colors hover:bg-foreground/5",
          compact ? "rounded-full" : "w-full gap-3 rounded-xl px-2 py-2",
        )}
      >
        <Avatar name={name} size={compact ? 30 : 36} />
        {compact ? null : (
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold">{name}</span>
            <span className="block text-xs text-muted-foreground">
              {me?.paid ? "Paid plan" : "Free plan"}
            </span>
          </span>
        )}
      </DropdownMenuTrigger>
      <DropdownMenuContent
        side={compact ? "bottom" : "top"}
        align={compact ? "end" : "start"}
        className="rounded-xl"
      >
        <DropdownMenuLinkItem render={<Link href={`/w/${current}/start`} />}>
          <ListChecks aria-hidden="true" />
          Get started
        </DropdownMenuLinkItem>
        <DropdownMenuLinkItem render={<Link href={`/w/${current}/settings`} />}>
          <CreditCard aria-hidden="true" />
          {me?.paid ? "Your plan" : "Upgrade"}
        </DropdownMenuLinkItem>
        <DropdownMenuItem onClick={() => signOut.mutate()}>
          <LogOut aria-hidden="true" />
          Log out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
