"use client";
/**
 * Everything the app knows, kept on this device. The screens read it with useApp().
 * `child.health` never leaves the device: lib/sync.ts builds what is sent to the server.
 */
import { useSyncExternalStore } from "react";
import type { Gender, Grid, WordClass } from "./words";

export type Health = { conditions: string[]; conditionOther: string; difficulties: string[]; allergy: string };
export type Child = {
  name: string;
  gender: Gender;
  birthYear: number;
  guardian: string;
  speech: string;
  touch: string;
  health: Health;
  loves: string[];
  grid: Grid;
  motion: boolean;
  games: 2 | 3 | 4;
};
export type Draft = Partial<Omit<Child, "health">> & { health: Health; step: number; noAccount?: boolean; pin?: Pin };
export type Pin = { salt: string; hash: string };
export type Remote = { boards?: import("./api").Snapshot[]; childId: string; boardId: string | null; tiles: Record<string, string> };
export type EventType = "tile_tap" | "sentence_spoken" | "sentence_cleared" | "board_opened" | "board_closed";
export type AppEvent = { id: string; type: EventType; at: string; word?: string; text?: string; count?: number; synced?: boolean };
export type CustomWord = { id: string; text: string; pic: string; glyph?: string; cls: WordClass };
export type Spot = { id: string; word: string; x: number; y: number };
export type PhotoBoard = { id: string; title: string; spots: Spot[] };
export type Routine = { id: string; title: string; icon: string; steps: string[] };

/** `v` 2: music is on by default. Earlier installs had it off without anyone choosing that. */
export type AudioPreferences = { v?: 2; effectsEnabled: boolean; effectsVolume: number; musicEnabled: boolean; musicVolume: number };
const defaultAudio: AudioPreferences = { v: 2, effectsEnabled: true, effectsVolume: 0.35, musicEnabled: true, musicVolume: 0.15 };

export type AppState = {
  v: 1;
  audio: AudioPreferences;
  draft: Draft | null;
  child: Child | null;
  pin: Pin | null;
  /** Clerk user who set the app up. Only this person can replace a forgotten PIN. */
  ownerId: string | null;
  /** Clerk session open when "I forgot" was pressed: a newer one is needed to choose a new PIN. */
  pinResetFrom: string | null;
  remote: Remote | null;
  hidden: string[];
  custom: CustomWord[];
  photos: PhotoBoard[];
  routines: Routine[];
  progress: { day: string; done: Record<string, number> };
  events: AppEvent[];
  run: string | null;
  stories: RemoteStory[];
  exercises: RemoteExercise[];
  /** Camera game: off until the parent allows it, with the objects they have at home. */
  show: {
    on: boolean;
    words: string[];
    /** Can this phone run the larger model? Unknown until it has been tried. */
    wide?: boolean;
  };
  pendingRounds: RoundProgress[];
};
export type RemotePage = { text: string; narration: string; label: string; glyph: string | null; audio_id?: string | null; pictogram_id?: string | null; image_path?: string | null };
export type RemoteStory = { id: string; title: string; kind: "story" | "routine"; pages: RemotePage[] };
export type RemoteChoice = { label: string; glyph: string | null; pictogram_id?: string | null; image_path?: string | null };
export type RoundProgress = {
  childId: string;
  session_id: string;
  exercise_id: string | null;
  correct_index: number;
  choice_count: number;
  picks: number[];
};
export type RemoteExercise = { id: string; audio_id?: string | null; instruction: string; target_word: string; correct_choice_index: number; choices: RemoteChoice[] };

export const emptyHealth: Health = { conditions: [], conditionOther: "", difficulties: [], allergy: "" };
const initial: AppState = {
  v: 1,
  audio: defaultAudio,
  draft: null,
  child: null,
  pin: null,
  ownerId: null,
  pinResetFrom: null,
  remote: null,
  hidden: [],
  custom: [],
  photos: [],
  routines: [
    { id: "morning", title: "الصباح", icon: "wake", steps: ["wake", "wash", "dress", "breakfast", "goschool"] },
    { id: "evening", title: "الليل", icon: "sleep", steps: ["eat", "brushteeth", "book", "sleep"] },
  ],
  progress: { day: "", done: {} },
  events: [],
  run: null,
  stories: [],
  exercises: [],
  show: { on: false, words: ["cup", "apple", "banana"] },
  pendingRounds: [],
};

const KEY = "fahm.v1";
let state: AppState | null = null;
const listeners = new Set<() => void>();

function read(): AppState {
  if (state) return state;
  try {
    const saved = localStorage.getItem(KEY);
    const parsed = saved ? JSON.parse(saved) : null;
    state = parsed ? { ...initial, ...parsed, audio: { ...defaultAudio, ...parsed.audio, ...(parsed.audio?.v !== 2 && { v: 2, musicEnabled: true }) } } : initial;
  } catch {
    state = initial;
  }
  return state!;
}
function emit() {
  listeners.forEach((l) => l());
}
export function update(change: Partial<AppState> | ((s: AppState) => Partial<AppState>)) {
  const s = read();
  state = { ...s, ...(typeof change === "function" ? change(s) : change) };
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* storage full or blocked: the app keeps working for this visit */
  }
  emit();
}
export function updateChild(change: Partial<Child>) {
  update((s) => (s.child ? { child: { ...s.child, ...change } } : {}));
}
export const getApp = read;
export function eraseAll() {
  state = initial;
  localStorage.removeItem(KEY);
  emit();
}
function subscribe(l: () => void) {
  listeners.add(l);
  const other = (e: StorageEvent) => {
    if (e.key === KEY) {
      state = null;
      l();
    }
  };
  window.addEventListener("storage", other);
  return () => {
    listeners.delete(l);
    window.removeEventListener("storage", other);
  };
}
/** null while the page is rendered on the server. */
export function useAppOrNull(): AppState | null {
  return useSyncExternalStore(subscribe, read, () => null);
}
/** For screens under <Ready>. */
export function useApp(): AppState {
  return useAppOrNull() ?? initial;
}

export const uid = () => crypto.randomUUID();
export const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

export function log(type: EventType, more: Pick<AppEvent, "word" | "text" | "count"> = {}) {
  const event: AppEvent = { id: uid(), type, at: new Date().toISOString(), ...more };
  update((s) => ({ events: [...s.events, event].slice(-4000) }));
}
