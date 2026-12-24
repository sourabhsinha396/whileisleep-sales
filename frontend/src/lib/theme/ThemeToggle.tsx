"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

/**
 * Switches between light and dark.
 *
 * `mounted` guard avoids the SSR/hydration mismatch trap: on the
 * server we cannot know which theme is stored, so we render a
 * placeholder with the same dimensions until the client takes over.
 * Without this the icon flickers on first paint.
 *
 * The button is a small ghost icon; the chrome on every page header
 * is already dense, and a labelled chip would crowd the layout.
 */
export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  // Placeholder during SSR + the first client render: same dimensions
  // as the real button so the header layout does not jump.
  if (!mounted) {
    return (
      <button
        type="button"
        aria-label="Toggle theme"
        className="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted-foreground"
        disabled
      >
        <span className="block h-3.5 w-3.5" aria-hidden="true" />
      </button>
    );
  }

  const isDark = theme === "dark";
  const Icon = isDark ? Moon : Sun;
  const label = isDark ? "Switch to light theme" : "Switch to dark theme";

  return (
    <button
      type="button"
      onClick={() => setTheme(isDark ? "light" : "dark")}
      aria-label={label}
      title={label}
      className="inline-flex h-7 w-7 items-center justify-center rounded-md text-muted-foreground transition hover:bg-muted hover:text-foreground"
    >
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
    </button>
  );
}

/**
 * Convenience wrapper for landing / auth / not-found pages that have
 * no header. Pins the toggle to the top-right with enough z-index to
 * sit above the page content. Pages that already have a header should
 * inline `<ThemeToggle>` directly instead.
 */
export function FloatingThemeToggle() {
  return (
    <div className="fixed right-4 top-4 z-40">
      <ThemeToggle />
    </div>
  );
}
