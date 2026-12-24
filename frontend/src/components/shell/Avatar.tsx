import { cn } from "@/lib/utils";

function initials(name: string) {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const last = words.length > 1 ? words[words.length - 1] : "";
  return ((words[0]?.charAt(0) ?? "?") + last.charAt(0)).toUpperCase();
}

/** A person as a soft disc of colour. The same name always gets the same colour. */
export function Avatar({
  name,
  size = 36,
  className,
}: {
  name: string;
  size?: number;
  className?: string;
}) {
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) | 0;
  const hue = Math.abs(hash) % 360;
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-grid shrink-0 place-items-center rounded-full font-semibold",
        className,
      )}
      style={{
        width: size,
        height: size,
        fontSize: size * 0.36,
        background: `oklch(0.9 0.06 ${hue})`,
        color: `oklch(0.38 0.1 ${hue})`,
      }}
    >
      {initials(name)}
    </span>
  );
}
