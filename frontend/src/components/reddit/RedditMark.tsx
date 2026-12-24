/** Reddit's face, on its orange. */
export function RedditMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 36 36" className={className} aria-hidden="true">
      <circle cx="18" cy="18" r="18" fill="#ff4500" />
      <path
        d="m18 13 1.5-6 5 1.1"
        fill="none"
        stroke="#fff"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <g fill="#fff">
        <circle cx="25.6" cy="8.4" r="2.1" />
        <circle cx="8.6" cy="17.6" r="2.8" />
        <circle cx="27.4" cy="17.6" r="2.8" />
        <ellipse cx="18" cy="20.4" rx="10" ry="7.2" />
      </g>
      <g fill="#ff4500">
        <circle cx="14.2" cy="18.8" r="1.8" />
        <circle cx="21.8" cy="18.8" r="1.8" />
      </g>
      <path
        d="M14 23.3c2.2 1.8 5.800 1.800 8 0"
        fill="none"
        stroke="#ff4500"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
    </svg>
  );
}
