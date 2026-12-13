const P = {
  back: "M5 12h14M13 6l6 6-6 6",
  next: "M19 12H5M11 6l-6 6 6 6",
  go: "M15 6l-6 6 6 6",
  check: "M5 12.5l4.5 4.5L19 7",
  x: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  erase: "M21 12l-6-6H4v12h11zM8 9.5l5 5M13 9.5l-5 5",
  lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 017 0v3",
  home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
  flag: "M6 21V4h12l-3 4 3 4H6",
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  bars: "M6 20v-6M12 20V5M18 20v-9",
  tune: "M4 7h9M19 7h1M4 17h1M11 17h9M16 4a3 3 0 110 6 3 3 0 010-6zM8 14a3 3 0 110 6 3 3 0 010-6z",
  camera: "M4 8h4l2-3h4l2 3h4v11H4zM12 10a3.5 3.5 0 110 7 3.5 3.5 0 010-7z",
  trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13",
  up: "M12 19V5M6 11l6-6 6 6",
  down: "M12 5v14M6 13l6 6 6-6",
  again: "M20 12a8 8 0 11-2.5-5.8M20 3v5h-5",
  user: "M12 4a4 4 0 110 8 4 4 0 010-8zM4.5 21c.5-4.5 3.5-6.5 7.5-6.5s7 2 7.5 6.5",
  help: "M9 9a3 3 0 116 .5c0 2-3 2-3 4.5M12 17.5v.5",
  off: "M4 4l16 16M8.5 8.5A6 6 0 006 12M12 18h.01M15.5 15.5a5 5 0 00-3.5-1.5M18 12a8.5 8.5 0 00-5-2.5",
  eyeoff: "M4 4l16 16M10 6.2A9 9 0 0121 12a12 12 0 01-2 3M6.5 7.5A12 12 0 003 12a9.5 9.5 0 0012 5.5",
  eye: "M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6zM12 9.5a2.5 2.5 0 110 5 2.5 2.5 0 010-5z",
  mic: "M12 3a3 3 0 013 3v5a3 3 0 01-6 0V6a3 3 0 013-3zM6 11a6 6 0 0012 0M12 17v4M9 21h6",
} as const;
export type IconName = keyof typeof P | "sound";
export function Icon({ name, size = 24 }: { name: IconName; size?: number }) {
  if (name === "sound")
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden className="shrink-0">
        <path d="M4 9.5v5h3.5L13 19V5L7.5 9.5z" fill="currentColor" />
        <path d="M16 9a4.5 4.5 0 010 6M18.5 6.5a8 8 0 010 11" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
      </svg>
    );
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="shrink-0">
      <path d={P[name]} />
    </svg>
  );
}
