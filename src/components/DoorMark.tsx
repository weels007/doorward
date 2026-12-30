/** The Doorward mark: an open doorway with a level threshold, drawn as
 * wayfinding signage. Decorative; the wordmark carries the name. */

export function DoorMark({ size = 40 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      aria-hidden="true"
      focusable="false"
      className="door-mark"
    >
      <rect x="4" y="4" width="40" height="40" fill="none" stroke="currentColor" strokeWidth="3" />
      <path d="M17 44 V12 L33 8 V44" fill="none" stroke="currentColor" strokeWidth="3" />
      <circle cx="29" cy="27" r="2.4" fill="currentColor" />
      <line x1="4" y1="44" x2="44" y2="44" stroke="currentColor" strokeWidth="3" />
    </svg>
  );
}
