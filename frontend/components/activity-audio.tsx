"use client";
import { useEffect, useState } from "react";
import { playEffect, refreshMusic, setActivityTrack, setMusicPaused, stopEffect, type Track } from "@/lib/activity-audio";
import { useApp } from "@/lib/store";

/** A track belongs to the current activity, not to the entire app. */
export function useActivityAudio(track: Track | null) {
  const { audio } = useApp();
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    setActivityTrack(track);
    const retry = () => refreshMusic();
    const visibility = () => {
      if (document.hidden) stopEffect();
      refreshMusic();
    };
    document.addEventListener("pointerdown", retry);
    document.addEventListener("keydown", retry);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      setActivityTrack(null);
      document.removeEventListener("pointerdown", retry);
      document.removeEventListener("keydown", retry);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [track]);
  useEffect(() => setMusicPaused(paused), [paused]);
  useEffect(() => refreshMusic(), [audio.musicEnabled, audio.musicVolume]);
  return {
    visible: !!track && audio.musicEnabled,
    paused,
    toggle: () => {
      const next = !paused;
      setMusicPaused(next);
      setPaused(next);
      if (next) void playEffect("pause");
    },
  };
}
export function MusicToggle({ control }: { control: ReturnType<typeof useActivityAudio> }) {
  if (!control.visible) return null;
  return <button type="button" aria-label={control.paused ? "شغّل الموسيقى" : "وقّف الموسيقى"} aria-pressed={!control.paused} onClick={control.toggle} className="flex h-14 shrink-0 items-center justify-center rounded-xl border-2 border-ink bg-white px-3 text-xl font-bold">{control.paused ? "♪ ×" : "♪"}</button>;
}
