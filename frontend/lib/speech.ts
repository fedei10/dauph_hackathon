"use client";
/**
 * Speaking order: a recording shipped with the app, then one kept from before,
 * then the server's Azure voice, then the phone's own Arabic voice.
 */
import manifest from "./audio-manifest.json";
import { api, type GetToken } from "./api";
import { getFile, putFile } from "./files";
import { getApp } from "./store";
import { beginSpeech, endSpeech, playEffect, stopEffect, type Effect } from "./activity-audio";

/** The one voice of the app: a folder in public/audio. Becomes "yasmin" once all her recordings are there. */
export const VOICE = "reem";

const files = manifest as Record<string, string>;
let token: GetToken = async () => null;
export const setSpeechToken = (t: GetToken) => {
  token = t;
};
let current: HTMLAudioElement | null = null;
let turn = 0;

async function source(text: string, voice: string, audioId?: string | null): Promise<string | null> {
  if (audioId && navigator.onLine) {
    const recording = await api<Blob>(token, `/speech/${audioId}`).catch(() => null);
    if (recording) return URL.createObjectURL(recording);
  }
  if (files[text]) return `/audio/${voice}/${files[text]}.mp3`;
  // "2": recordings without the long silence around them.
  const key = `2:${text}`;
  const kept = await getFile("audio", key).catch(() => undefined);
  if (kept) return URL.createObjectURL(kept);
  const childId = getApp().remote?.childId;
  if (!childId || !navigator.onLine) return null;
  try {
    const { audio_id } = await api<{ audio_id: string }>(token, "/speech/generate", {
      body: { child_id: childId, text },
    });
    const blob = await api<Blob>(token, `/speech/${audio_id}`);
    await putFile("audio", key, blob).catch(() => undefined);
    return URL.createObjectURL(blob);
  } catch {
    return null;
  }
}
function play(a: HTMLAudioElement, onPlaying?: () => void) {
  return new Promise<void>((done) => {
    const url = a.src;
    current = a;
    const end = () => {
      if (url.startsWith("blob:")) URL.revokeObjectURL(url);
      done();
    };
    if (onPlaying) a.onplaying = onPlaying;
    a.onended = a.onerror = a.onpause = end;
    a.play().catch(end);
  });
}
function phoneVoice(text: string, onPlaying?: () => void) {
  return new Promise<void>((done) => {
    if (!("speechSynthesis" in window)) return done();
    const v = speechSynthesis.getVoices().find((x) => x.lang === "ar-TN") ?? speechSynthesis.getVoices().find((x) => x.lang.startsWith("ar"));
    if (!v) return done();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v;
    u.lang = v.lang;
    u.rate = 0.9;
    if (onPlaying) u.onstart = onPlaying;
    u.onend = u.onerror = () => done();
    speechSynthesis.speak(u);
  });
}
export function hush() {
  turn++;
  current?.pause();
  current = null;
  stopEffect();
  if (typeof window !== "undefined" && "speechSynthesis" in window) speechSynthesis.cancel();
  endSpeech();
}
/**
 * Says the parts one after the other, with only a very short pause between them. A new call stops the one before.
 * `cue` is a short sound played first. `on` gets the number of the part being said. `audioId` is a recording kept on the server.
 */
export async function say(
  parts: string | string[],
  { audioId, cue, on, onPlaying, voice = VOICE }: { audioId?: string | null; cue?: Effect; on?: (n: number) => void; onPlaying?: () => void; voice?: string } = {},
) {
  hush();
  const mine = turn;
  // The music waits until everything is said.
  beginSpeech();
  const list = Array.isArray(parts) ? parts : [parts];
  // All are loaded from the start, so that nothing is waited for between two words.
  const clips = list.map(async (text) => {
    const url = await source(text, voice, audioId);
    if (!url) return null;
    // Recording can interrupt a pending fetch before its blob has a consumer.
    if (mine !== turn) {
      if (url.startsWith("blob:")) URL.revokeObjectURL(url);
      return null;
    }
    const a = new Audio(url);
    a.preload = "auto";
    return a;
  });
  if (cue) await playEffect(cue, true);
  for (const [i, text] of list.entries()) {
    if (mine !== turn) break;
    const clip = await clips[i];
    if (mine !== turn) break;
    on?.(i);
    await (clip ? play(clip, onPlaying) : phoneVoice(text, onPlaying));
  }
  if (mine === turn) return endSpeech();
  // What was loaded and not played.
  for (const c of clips) void c.then((a) => {
    if (!a?.src.startsWith("blob:")) return;
    const url = a.src;
    a.removeAttribute("src");
    a.load();
    URL.revokeObjectURL(url);
  });
}
