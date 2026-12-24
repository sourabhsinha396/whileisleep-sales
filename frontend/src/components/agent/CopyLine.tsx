"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { cn } from "@/lib/utils";

/** Something to paste elsewhere, with a button that copies it. */
export function CopyLine({
  text,
  label,
  plain,
}: {
  text: string;
  label: string;
  /** Words rather than code. */
  plain?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      toast.error("Couldn't copy it. Select the text instead.");
    }
  };
  const Icon = copied ? Check : Copy;
  return (
    <div className="flex items-start gap-2 rounded-xl border border-input bg-background py-1.5 pr-1.5 pl-4">
      <span
        className={cn(
          "min-w-0 flex-1 py-1.5 text-sm break-words whitespace-pre-line",
          !plain && "font-mono text-[13px] break-all",
        )}
      >
        {text}
      </span>
      <button
        type="button"
        onClick={copy}
        aria-label={`Copy ${label}`}
        className="btn btn-quiet h-9! px-3!"
      >
        <Icon aria-hidden="true" />
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
