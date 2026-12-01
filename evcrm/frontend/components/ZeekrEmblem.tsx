/** The ZEEKR emblem (square with the stepped line), drawn as SVG so it stays sharp at any size. */
export function ZeekrEmblem({ className = "", title }: { className?: string; title?: string }) {
  return (
    <svg
      viewBox="0 0 100 100"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth={8}
      strokeLinejoin="miter"
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      <rect x="4" y="4" width="92" height="92" />
      <path d="M38 4 V36 L62 60 V96" />
    </svg>
  );
}
