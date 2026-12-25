"use client";

import Cal, { getCalApi } from "@calcom/embed-react";
import { ExternalLink } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";

export const CAL_LINK = "nofoobar/whileisleep-demo";
/** Keeps this calendar's messages apart from any other on the page. */
const NAMESPACE = "whileisleep-demo";

// Hex, because the calendar is another site's frame and cannot read our colours.
const BRAND = {
  light: { "cal-brand": "#3a66b5" },
  dark: { "cal-brand": "#98b2de" },
};

/** The booking calendar, which is Cal.com's own page in a frame. */
export function DemoCalendar() {
  const { resolvedTheme } = useTheme();
  const theme = resolvedTheme === "dark" ? "dark" : "light";

  // Only the browser knows it, so it is not in the page the server sends.
  const [zone, setZone] = useState("");
  useEffect(() => {
    const name = Intl.DateTimeFormat("en", { timeZoneName: "longGeneric" })
      .formatToParts()
      .find((part) => part.type === "timeZoneName");
    setZone(name?.value ?? "");
  }, []);

  useEffect(() => {
    let left = false;
    getCalApi({ namespace: NAMESPACE }).then((cal) => {
      if (left) return;
      cal("ui", {
        theme,
        cssVarsPerTheme: BRAND,
        // The page beside it says what the call is.
        hideEventTypeDetails: true,
        layout: "month_view",
      });
    });
    return () => {
      left = true;
    };
  }, [theme]);

  return (
    <div>
      {/* The frame grows to fit its month. The minimum keeps the page from jumping while it loads. */}
      <div className="min-h-[24rem] sm:min-h-[30rem]">
        <Cal
          namespace={NAMESPACE}
          calLink={CAL_LINK}
          style={{ width: "100%" }}
          config={{ layout: "month_view", useSlotsViewOnSmallScreen: "true" }}
        />
      </div>
      <p className="mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <span>{zone ? `Times are in ${zone}.` : "\u00a0"}</span>
        {/* For when a blocker or a slow network keeps the frame empty. */}
        <a
          href={`https://cal.com/${CAL_LINK}`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 hover:text-foreground"
        >
          Open the calendar in a new tab
          <ExternalLink className="size-3.5" aria-hidden="true" />
        </a>
      </p>
    </div>
  );
}
