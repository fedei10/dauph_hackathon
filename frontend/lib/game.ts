import { atHome, canShow } from "./show";
import type { AppState } from "./store";
import { pictureFor, word, type Word } from "./words";

/** `show`: the child shows the real object to the camera. The choices are for when that is not possible. */
export type Round = { target: Word; choices: Word[]; show?: boolean };
const shuffle = <T,>(a: T[]) => {
  const b = [...a];
  for (let i = b.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [b[i], b[j]] = [b[j], b[i]];
  }
  return b;
};
const FIRST = ["water", "eat", "drink", "ball", "help", "home", "bread", "apple", "sleep", "toilet", "mama", "baba"];
const ROUNDS = 5;

/** Approved exercises first, then words the child loves and uses, then everyday words. */
export function makeGame(s: AppState): Round[] {
  const g = s.child!.gender;
  const approved: Round[] = s.exercises.slice(0, 2).flatMap((e) => {
    const choices = e.choices.map((c, i) => ({ id: `${e.id}-${i}`, text: c.label, cls: "things" as const, img: pictureFor(c.label, g) ?? "" }));
    return choices.length > 1 && choices.every((c) => c.img) ? [{ target: choices[e.correct_choice_index], choices }] : [];
  });
  const uses = new Map<string, number>();
  for (const e of s.events) if (e.type === "tile_tap" && e.word) uses.set(e.word, (uses.get(e.word) ?? 0) + 1);
  const used = [...uses].sort((a, b) => b[1] - a[1]).map(([id]) => id);
  const pool = [...new Set([...s.child!.loves, ...used, ...FIRST])].filter((id) => {
    try {
      // Only words a picture shows clearly: «نحب» or «توّا» would be a guess.
      return FIRST.includes(id) || ["things", "people"].includes(word(id).cls) || s.child!.loves.includes(id);
    } catch {
      return false;
    }
  });
  const targets = shuffle(pool.slice(0, 12)).slice(0, ROUNDS - approved.length);
  return [
    ...approved,
    ...targets.map((id) => {
      const others = shuffle(pool.filter((x) => x !== id)).slice(0, s.child!.games - 1);
      return { target: word(id, g), choices: shuffle([id, ...others]).map((x) => word(x, g)) };
    }),
  ];
}

/** Objects the parent said are at home. */
export function makeShowGame(s: AppState): Round[] {
  const g = s.child!.gender;
  const all = canShow(s.show.wide);
  return shuffle(atHome(s.show))
    .slice(0, 3)
    .map((id) => ({
      target: word(id, g),
      choices: shuffle([id, ...shuffle(all.filter((x) => x !== id)).slice(0, s.child!.games - 1)]).map((x) => word(x, g)),
      show: true,
    }));
}
