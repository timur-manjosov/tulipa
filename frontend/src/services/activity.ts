/** Activity timeline (v1.3): grouping of repeated messages and filter categories. Pure. */

export interface FeedItem {
  id: string;
  ts: string;
  level: string;
  text: { de: string; en: string };
}

export type FeedFilter = "all" | "trades" | "rejections" | "system";
export const FEED_FILTERS: readonly FeedFilter[] = ["all", "trades", "rejections", "system"];

export function feedCategory(level: string): Exclude<FeedFilter, "all"> {
  if (level === "trade") return "trades";
  if (level === "decision") return "rejections";
  return "system";
}

export interface FeedGroup {
  /** id of the newest item – stable while older items join the group */
  id: string;
  level: string;
  /** the shared message (without the token prefix when subjects differ) */
  text: string;
  /** token prefixes like "S11212 (solana)", newest first, without duplicates */
  subjects: string[];
  count: number;
  newest: string;
  oldest: string;
}

// "S11212 (solana): Maximale Anzahl offener Positionen."
const SUBJECT = /^(\S+ \([a-z]+\)): (.+)$/s;

function split(text: string): { subject: string | null; rest: string } {
  const m = SUBJECT.exec(text);
  return m && m[1] && m[2] ? { subject: m[1], rest: m[2] } : { subject: null, rest: text };
}

/**
 * Merge consecutive items (newest first) that say the same thing: identical text, or the same
 * message about different tokens ("S1 (solana): Max positions", "S2 (solana): Max positions").
 */
export function groupFeed(items: readonly FeedItem[], pick: (t: FeedItem["text"]) => string): FeedGroup[] {
  const groups: FeedGroup[] = [];
  for (const item of items) {
    const { subject, rest } = split(pick(item.text));
    const last = groups[groups.length - 1];
    if (last && last.level === item.level && last.text === rest && (subject === null) === (last.subjects.length === 0)) {
      last.count += 1;
      last.oldest = item.ts;
      if (subject && !last.subjects.includes(subject)) last.subjects.push(subject);
      continue;
    }
    groups.push({ id: item.id, level: item.level, text: rest, subjects: subject ? [subject] : [], count: 1, newest: item.ts, oldest: item.ts });
  }
  return groups;
}

/** Display text: with a single token the original wording, otherwise the shared message. */
export function groupText(group: FeedGroup): string {
  return group.subjects.length === 1 ? `${group.subjects[0] ?? ""}: ${group.text}` : group.text;
}

/** Whole minutes between the oldest and the newest item (at least 1). */
export function groupSpanMinutes(group: FeedGroup): number {
  const ms = new Date(group.newest).getTime() - new Date(group.oldest).getTime();
  return Math.max(1, Math.round(ms / 60_000));
}
