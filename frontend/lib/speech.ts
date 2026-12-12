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

const files = manifest as Record<string, string>;
let token: GetToken = async () => null;
export const setSpeechToken = (t: GetToken) => {
  token = t;
};
let current: HTMLAudioElement | null = null;
let turn = 0;

async function source(text: string, voice: string): Promise<string | null> {
  if (files[text]) return `/audio/${voice}/${files[text]}.mp3`;
  const key = `${voice}:${text}`;
  const kept = await getFile("audio", key).catch(() => undefined);
  if (kept) return URL.createObjectURL(kept);
  const childId = getApp().remote?.childId;
  if (!childId || !navigator.onLine) return null;
  try {
    const { audio_id } = await api<{ audio_id: string }>(token, "/speech/generate", {
      body: { child_id: childId, text, voice: voice === "hedi" ? "ar-TN-HediNeural" : "ar-TN-ReemNeural" },
    });
    const blob = await api<Blob>(token, `/speech/${audio_id}`);
    await putFile("audio", key, blob).catch(() => undefined);
    return URL.createObjectURL(blob);
  } catch {
    return null;
  }
}
function play(url: string) {
  return new Promise<void>((done) => {
    const a = new Audio(url);
    current = a;
    const end = () => {
      if (url.startsWith("blob:")) URL.revokeObjectURL(url);
      done();
    };
    a.onended = a.onerror = a.onpause = end;
    a.play().catch(end);
  });
}
function phoneVoice(text: string) {
  return new Promise<void>((done) => {
    if (!("speechSynthesis" in window)) return done();
    const v = speechSynthesis.getVoices().find((x) => x.lang === "ar-TN") ?? speechSynthesis.getVoices().find((x) => x.lang.startsWith("ar"));
    if (!v) return done();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v;
    u.lang = v.lang;
    u.rate = 0.9;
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
/** Says the parts one after the other. A new call stops the one before. */
export async function say(parts: string | string[], voice = getApp().child?.voice ?? "reem", cue?: Effect) {
  hush();
  const mine = turn;
  beginSpeech();
  try {
    if (cue) await playEffect(cue, true);
    if (mine !== turn) return;
    for (const text of Array.isArray(parts) ? parts : [parts]) {
      const url = await source(text, voice);
      if (mine !== turn) {
        if (url?.startsWith("blob:")) URL.revokeObjectURL(url);
        return;
      }
      await (url ? play(url) : phoneVoice(text));
      if (mine !== turn) return;
    }
  } finally {
    if (mine === turn) endSpeech();
  }
}
