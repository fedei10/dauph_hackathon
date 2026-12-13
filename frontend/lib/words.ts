import index from "@/public/assets/pictograms/index.json";

export type WordClass = "people" | "actions" | "describing" | "things" | "social" | "feelings";
export type Gender = "boy" | "girl";
export type Word = { id: string; text: string; cls: WordClass; img: string; pictogramId?: string };
export type Grid = 6 | 12 | 24;

type Entry = { id: string; derja: string; class: string; group: string; files: string[] };
const entries = index as Entry[];
const byId = new Map(entries.map((e) => [e.id, e]));

/** Feminine forms, used when the child is a girl. */
export const FEMININE: Record<string, string> = {
  happy: "فرحانة",
  sad: "حزينة",
  angry: "غضبانة",
  upset: "مقلقة",
  scared: "خايفة",
  tired: "تاعبة",
  sick: "مريضة",
};

/** Clearer wording than the picture's own name. «زيد» asks for more, «زادة» means "also". */
const RENAMED: Record<string, string> = {
  more: "زيد",
};

export function word(id: string, gender: Gender = "boy"): Word {
  const e = byId.get(id);
  if (!e) throw new Error(`Unknown word: ${id}`);
  const file = e.files.find((f) => f.endsWith(`-${gender}`)) ?? e.files[0];
  return {
    id,
    text: (gender === "girl" && FEMININE[id]) || RENAMED[id] || e.derja,
    cls: e.class as WordClass,
    img: `/assets/pictograms/colour/${file}.svg`,
  };
}

/** An emoji as a picture, for approved words that have no drawing yet. */
export const glyphImg = (glyph: string) =>
  `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text x="50" y="54" font-size="76" text-anchor="middle" dominant-baseline="middle">${glyph.replace(/[<>&]/g, "")}</text></svg>`)}`;
export function serverPicture(p: { label: string; glyph: string | null; pictogram_id?: string | null; image_path?: string | null }, gender: Gender) {
  return {
    pictogramId: p.image_path && p.pictogram_id ? p.pictogram_id : undefined,
    img: pictureFor(p.label, gender) ?? glyphImg(p.glyph || "❔"),
  };
}

export function tileWord(tile: import("./api").Snapshot["tiles"][number], gender: Gender): Word {
  const p = tile.pictogram;
  return {
    id: tile.tile_id, text: tile.label, cls: "things",
    ...serverPicture({ label: tile.label, glyph: p?.glyph ?? null, image_path: p?.image_path, pictogram_id: p?.id }, gender),
  };
}

export const customWord = (c: { id: string; text: string; pic: string; glyph?: string; cls: WordClass }, gender: Gender): Word => ({
  id: c.id,
  text: c.text,
  cls: c.cls,
  img: c.glyph ? glyphImg(c.glyph) : word(c.pic, gender).img,
});

export const allWordIds = entries.map((e) => e.id);

/** Picture for a word coming from the server, matched on its text. */
export function pictureFor(text: string | null | undefined, gender: Gender): string | null {
  if (!text) return null;
  const clean = text.replace(/[ً-ْ]/g, "").trim();
  const hit = entries.find((e) => e.derja.replace(/[ً-ْ]/g, "") === clean);
  return hit ? word(hit.id, gender).img : (SERVER_TEXT[clean] && word(SERVER_TEXT[clean], gender).img) || null;
}
const SERVER_TEXT: Record<string, string> = { "زيد": "more", "بيت الراحة": "toilet", "مقلق": "upset" };

/** Our word ids → pictogram slugs of the server's starter board. */
export const SERVER_SLUG: Record<string, string> = { mama: "mom", baba: "dad" };

/**
 * Word pages. Places never move: a page always shows the same words in the same order,
 * because children learn where a word is with their hands.
 */
export const PAGES = [
  {
    id: "core",
    label: "أساسي",
    icon: "hello",
    words: {
      6: ["want", "help", "yes", "no", "toilet", "stop"],
      12: ["want", "dont-want", "help", "yes", "no", "more", "eat", "drink", "play", "toilet", "hurt", "stop"],
      24: [
        "want", "dont-want", "help", "more", "yes", "no", "stop", "what", "where", "now", "mama", "baba",
        "eat", "drink", "play", "sleep", "water", "bread", "toilet", "outside", "happy", "upset", "hurt", "thank-you",
      ],
    },
  },
  {
    id: "food",
    label: "ماكلة",
    icon: "bread",
    words: ["water", "bread", "milk", "juice", "apple", "banana", "couscous", "pasta", "yogurt", "cheese", "egg", "biscuit",
      "soup", "rice", "chicken", "fish", "sandwich", "pizza", "fries", "orange", "dates", "chocolate", "icecream", "tea"],
  },
  {
    id: "fun",
    label: "لعب",
    icon: "ball",
    words: ["ball", "toycar", "blocks", "puzzle", "doll", "draw", "swing", "slide", "balloon", "bubbles", "bicycle", "book",
      "teddy", "train", "plane", "dinosaur", "playdough", "darbouka", "crayons", "kite", "robot", "bucket", "scooter", "marbles"],
  },
  {
    id: "me",
    label: "حالتي",
    icon: "happy",
    words: ["happy", "sad", "angry", "scared", "tired", "upset", "pain", "headache", "toothache", "sick", "hot", "cold"],
  },
  {
    id: "world",
    label: "عالمي",
    icon: "home",
    words: ["mama", "baba", "brother", "sister", "grandma", "grandpa", "home", "school", "outside", "shop", "sea", "teacher",
      "friend", "doctor", "baby", "mosque", "taxi", "louage", "bus", "bag", "birthday", "eid", "ramadan", "medicine"],
  },
] as const;
export type PageId = (typeof PAGES)[number]["id"] | "mine";

export function pageWords(id: PageId, grid: Grid): readonly string[] {
  const p = PAGES.find((x) => x.id === id);
  if (!p) return [];
  return Array.isArray(p.words) ? (p.words as readonly string[]) : (p.words as Record<Grid, readonly string[]>)[grid];
}

export const TILE: Record<WordClass, string> = {
  people: "bg-sun-soft",
  actions: "bg-teal-soft",
  describing: "bg-sky-soft",
  things: "bg-coral-soft",
  social: "bg-pink-soft",
  feelings: "bg-lilac-soft",
};

/** Steps a parent can put in a routine. */
export const ROUTINE_STEPS = ["wake", "pee", "wash", "washhands", "brushteeth", "shower", "dress", "breakfast", "eat",
  "goschool", "play", "draw", "book", "sleep"];

export const LOVES = ["ball", "toycar", "darbouka", "draw", "book", "sea", "swing", "bubbles", "dinosaur", "doll", "puzzle", "biscuit"];
