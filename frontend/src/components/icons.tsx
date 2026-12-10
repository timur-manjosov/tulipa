/**
 * Navigation icons as inline SVG (24×24, stroke = currentColor). Decorative only:
 * the link text next to them is what screen readers read, so they are aria-hidden.
 */
export type NavKey =
  | "cockpit"
  | "overview"
  | "goal"
  | "chains"
  | "trading"
  | "agents"
  | "safety"
  | "proposals"
  | "report"
  | "logs"
  | "settings"
  | "help";

const PATHS: Record<NavKey, string[]> = {
  // gauge
  cockpit: ["M4 15a8 8 0 1 1 16 0", "M12 15l4-5", "M12 15h.01"],
  // grid of four
  overview: ["M4 4h7v7H4z", "M13 4h7v7h-7z", "M4 13h7v7H4z", "M13 13h7v7h-7z"],
  // target
  goal: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M12 7a5 5 0 1 0 0 10a5 5 0 1 0 0-10", "M12 11a1 1 0 1 0 0 2a1 1 0 1 0 0-2"],
  // chain links
  chains: ["M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1", "M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"],
  // up/down arrows
  trading: ["M7 4v16", "M3 8l4-4l4 4", "M17 20V4", "M13 16l4 4l4-4"],
  // nodes
  agents: ["M12 3a3 3 0 1 0 0 6a3 3 0 1 0 0-6", "M5 15a3 3 0 1 0 0 6a3 3 0 1 0 0-6", "M19 15a3 3 0 1 0 0 6a3 3 0 1 0 0-6", "M12 9v3", "M12 12l-5 4", "M12 12l5 4"],
  // shield
  safety: ["M12 3l8 3v6c0 4.5-3.4 8.3-8 9c-4.6-.7-8-4.5-8-9V6z", "M9 12l2 2l4-4"],
  // pencil
  proposals: ["M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z", "M13.5 6.5l4 4"],
  // document
  report: ["M6 3h9l4 4v14H6z", "M14 3v5h5", "M9 13h6", "M9 17h6"],
  // lines
  logs: ["M4 6h16", "M4 12h16", "M4 18h10"],
  // sliders
  settings: ["M4 7h10", "M18 7h2", "M16 5v4", "M4 17h2", "M10 17h10", "M8 15v4"],
  // question mark in circle
  help: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6", "M12 17h.01"],
};

/** Interface symbols in the same style (24 px grid, 1.8 px stroke, round caps). */
const UI_PATHS = {
  sun: ["M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8", "M12 2v2", "M12 20v2", "M4.9 4.9l1.4 1.4", "M17.7 17.7l1.4 1.4", "M2 12h2", "M20 12h2", "M4.9 19.1l1.4-1.4", "M17.7 6.3l1.4-1.4"],
  moon: ["M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"],
  monitor: ["M3 5h18v11H3z", "M8 20h8", "M12 16v4"],
  arrowUp: ["M12 19V5", "M6 11l6-6l6 6"],
  download: ["M12 4v11", "M7 10l5 5l5-5", "M5 20h14"],
  printer: ["M7 8V3h10v5", "M7 17H4v-7a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v7h-3", "M7 14h10v7H7z"],
  pause: ["M9 5v14", "M15 5v14"],
  play: ["M7 5l12 7l-12 7z"],
  activity: ["M3 12h4l3-8l4 16l3-8h4"],
  droplet: ["M12 3c3.5 4.2 6 7.6 6 11a6 6 0 0 1-12 0c0-3.4 2.5-6.8 6-11z"],
  arrowDown: ["M12 5v14", "M6 13l6 6l6-6"],
  check: ["M5 12.5l4.5 4.5L19 7.5"],
  close: ["M6 6l12 12", "M18 6L6 18"],
  chevronDown: ["M6 9l6 6l6-6"],
  chevronLeft: ["M15 6l-6 6l6 6"],
  chevronRight: ["M9 6l6 6l-6 6"],
  more: ["M5 12h.01", "M12 12h.01", "M19 12h.01"],
  logout: ["M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3", "M10 16l-4-4l4-4", "M6 12h10"],
  external: ["M14 4h6v6", "M20 4l-9 9", "M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4"],
  info: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M12 11v5", "M12 8h.01"],
  warning: ["M12 4l9 16H3z", "M12 10v4", "M12 17h.01"],
  alert: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M12 8v5", "M12 16h.01"],
  power: ["M12 3v8", "M6.3 6.8a8 8 0 1 0 11.4 0"],
  buy: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M12 8v8", "M8 12h8"],
  sell: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M8 12h8"],
  reject: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M5.6 5.6l12.8 12.8"],
  search: ["M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14", "M20 20l-4-4"],
  eye: ["M2 12s3.6-7 10-7s10 7 10 7s-3.6 7-10 7S2 12 2 12z", "M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6"],
  eyeOff: ["M3 3l18 18", "M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4", "M6.6 6.6A17 17 0 0 0 2 12s3.6 7 10 7a9.7 9.7 0 0 0 5.4-1.6", "M9.9 9.9a3 3 0 0 0 4.2 4.2"],
  clock: ["M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18", "M12 7v5l3 2"],
  sidebar: ["M4 4h16v16H4z", "M9 4v16"],
  dot: ["M12 10a2 2 0 1 0 0 4a2 2 0 1 0 0-4"],
  user: ["M12 4a4 4 0 1 0 0 8a4 4 0 1 0 0-8", "M4 20c1.5-3.5 4.5-5 8-5s6.5 1.5 8 5"],
} as const;
export type IconName = keyof typeof UI_PATHS;

export function Icon({ name, className = "h-5 w-5", strokeWidth = 1.8 }: { name: IconName; className?: string; strokeWidth?: number }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true" focusable="false">
      {UI_PATHS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

export function NavIcon({ name, className = "" }: { name: NavKey; className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      {PATHS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}
