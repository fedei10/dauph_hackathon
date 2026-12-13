"use client";
import { getApp } from "./store";

export const EFFECTS = ["tap", "select", "correct", "try_again", "next", "activity_start", "complete", "pause"] as const;
export const TRACKS = ["gentle_play", "picture_matching", "quiet_story", "daily_routine"] as const;
export type Effect = typeof EFFECTS[number];
export type Track = typeof TRACKS[number];
const url = (kind: "sfx" | "music", name: string) => `/audio/fahm/${kind}/${name}.mp3`;
export const activityAudioFiles = [...EFFECTS.map(n => url("sfx", n)), ...TRACKS.map(n => url("music", n))];

let music: HTMLAudioElement | null = null;
let musicTrack: Track | null = null;
let musicPaused = false;
let speechBusy = false;
let effect: HTMLAudioElement | null = null;
let finishEffect: (() => void) | null = null;
let playingMusic = false;
const gain = (n: number, fallback: number) => Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : fallback;

export function refreshMusic() {
  if (typeof document === "undefined" || !musicTrack) return;
  const settings = getApp().audio;
  if (!settings.musicEnabled || musicPaused || speechBusy || effect || document.hidden || settings.musicVolume <= 0) {
    music?.pause();
    return;
  }
  if (!music) {
    music = new Audio(url("music", musicTrack));
    music.loop = true;
    music.preload = "auto";
  }
  music.volume = gain(settings.musicVolume, 0.15);
  if (!music.paused || playingMusic) return;
  const active = music;
  playingMusic = true;
  void active.play().catch(() => undefined).finally(() => {
    if (music === active) {
      playingMusic = false;
      if (speechBusy || effect || musicPaused || document.hidden || !getApp().audio.musicEnabled || getApp().audio.musicVolume <= 0) active.pause();
    }
  });
}
export function setActivityTrack(track: Track | null) {
  if (musicTrack !== track) {
    music?.pause();
    music = null;
    playingMusic = false;
    musicTrack = track;
  }
  refreshMusic();
}
export function setMusicPaused(paused: boolean) {
  musicPaused = paused;
  refreshMusic();
}
export function beginSpeech() {
  speechBusy = true;
  music?.pause();
}
export function endSpeech() {
  speechBusy = false;
  refreshMusic();
}
/**
 * A short sound when the child moves to another screen or presses a button that says nothing.
 * It plays on its own, so the next screen stopping the voice does not cut it.
 */
export function playTap(name: "tap" | "select" = "tap") {
  if (typeof Audio === "undefined" || document.hidden) return;
  const settings = getApp().audio;
  if (!settings.effectsEnabled || settings.effectsVolume <= 0) return;
  const a = new Audio(url("sfx", name));
  a.volume = gain(settings.effectsVolume, 0.35);
  void a.play().catch(() => undefined);
}
export function stopEffect() {
  effect?.pause();
  finishEffect?.();
}
/** A single non-overlapping cue; errors or blocked autoplay never hold speech indefinitely. */
export function playEffect(name: Effect, beforeSpeech = false): Promise<void> {
  if (speechBusy && !beforeSpeech) return Promise.resolve();
  stopEffect();
  if (typeof Audio === "undefined" || document.hidden) return Promise.resolve();
  const settings = getApp().audio;
  if (!settings.effectsEnabled || settings.effectsVolume <= 0) return Promise.resolve();
  music?.pause();
  return new Promise(resolve => {
    const a = new Audio(url("sfx", name));
    a.volume = gain(settings.effectsVolume, 0.35);
    effect = a;
    let settled = false;
    const done = () => {
      if (settled) return;
      settled = true;
      clearTimeout(timeout);
      a.onended = a.onerror = a.onpause = null;
      if (effect === a) { effect = null; finishEffect = null; }
      refreshMusic();
      resolve();
    };
    const timeout = window.setTimeout(() => { a.pause(); done(); }, 3500);
    finishEffect = done;
    a.onended = a.onerror = a.onpause = done;
    void a.play().catch(done);
  });
}
