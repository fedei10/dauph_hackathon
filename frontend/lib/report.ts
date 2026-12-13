import type { AppState } from "./store";
import { customWord, tileWord, word, type Word } from "./words";

const dayKey = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
const DAYS = ["الأحد", "الإثنين", "الثلاث", "الإربعاء", "الخميس", "الجمعة", "السبت"];
export type Report = { taps: number; sentences: number; different: number; longest: string | null; top: { word: Word; n: number }[]; days: { label: string; n: number }[] };

/** Counts only what happened. It never judges or scores the child. */
export function report(s: AppState, days: number): Report {
  const g = s.child!.gender;
  const keys = Array.from({ length: days }, (_, i) => {
    const d = new Date();
    d.setDate(d.getDate() - (days - 1 - i));
    return { key: dayKey(d), label: DAYS[d.getDay()] };
  });
  const inside = new Set(keys.map((k) => k.key));
  const events = s.events.filter((e) => inside.has(dayKey(new Date(e.at))));
  const taps = events.filter((e) => e.type === "tile_tap");
  const spoken = events.filter((e) => e.type === "sentence_spoken");
  const counts = new Map<string, number>();
  for (const t of taps) if (t.word) counts.set(t.word, (counts.get(t.word) ?? 0) + 1);
  const tiles = new Map(s.remote?.boards?.flatMap((b) => b.tiles.map((t) => [t.tile_id, t] as const)));
  const find = (id: string): Word | null => {
    const own = s.custom.find((c) => c.id === id);
    if (own) return customWord(own, g);
    const tile = tiles.get(id);
    if (tile) return tileWord(tile, g);
    try {
      return word(id, g);
    } catch {
      return null;
    }
  };
  return {
    taps: taps.length,
    sentences: spoken.length,
    different: counts.size,
    longest: spoken.reduce<{ n: number; t: string | null }>((a, e) => ((e.count ?? 0) > a.n ? { n: e.count!, t: e.text ?? null } : a), { n: 1, t: null }).t,
    top: [...counts].sort((a, b) => b[1] - a[1]).flatMap(([id, n]) => { const w = find(id); return w ? [{ word: w, n }] : []; }).slice(0, 6),
    days: keys.map((k) => ({ label: k.label, n: taps.filter((t) => dayKey(new Date(t.at)) === k.key).length })),
  };
}
/** Arabic counts: 1, 2, 3–10 and above 10 take different forms. */
export function count(n: number, one: string, two: string, few: string) {
  return n === 1 ? one : n === 2 ? two : n >= 3 && n <= 10 ? `${n} ${few}` : `${n} ${one.split(" ")[0]}`;
}
