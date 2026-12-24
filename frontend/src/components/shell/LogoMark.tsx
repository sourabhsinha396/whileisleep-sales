import Image from "next/image";

/** Always beside the name, so it needs no text of its own. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <Image
      src="/brand/logo.png"
      alt=""
      width={128}
      height={128}
      // Small, and at the top of every page: resizing it would only make it late.
      unoptimized
      loading="eager"
      className={className}
    />
  );
}
