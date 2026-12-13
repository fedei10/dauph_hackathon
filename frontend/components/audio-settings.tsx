"use client";
import { playEffect } from "@/lib/activity-audio";
import { update, useApp } from "@/lib/store";

export function AudioSettings() {
  const { audio } = useApp();
  const change = (value: Partial<typeof audio>) => update(s => ({ audio: { ...s.audio, ...value } }));
  return (
    <section className="mt-6 space-y-5 rounded-3xl border-2 border-ink p-5" aria-label="أصوات اللعب">
      <h2 className="text-xl font-bold">أصوات اللعب</h2>
      <label className="flex items-center gap-3 font-bold"><input type="checkbox" checked={audio.effectsEnabled} onChange={e => change({ effectsEnabled: e.target.checked })} /> أصوات اللعب</label>
      <label className="block">قوّة أصوات اللعب: {Math.round(audio.effectsVolume * 100)}%<input className="mt-2 block w-full" type="range" min={0} max={100} step={5} value={Math.round(audio.effectsVolume * 100)} onChange={e => change({ effectsVolume: Number(e.target.value) / 100 })} /></label>
      <button type="button" disabled={!audio.effectsEnabled} onClick={() => void playEffect("correct")} className="rounded-xl border-2 border-ink px-4 py-2 font-bold disabled:opacity-50">جرّب الصوت</button>
      <label className="flex items-center gap-3 font-bold"><input type="checkbox" checked={audio.musicEnabled} onChange={e => change({ musicEnabled: e.target.checked })} /> الموسيقى في الأنشطة</label>
      <label className="block">قوّة الموسيقى: {Math.round(audio.musicVolume * 100)}%<input className="mt-2 block w-full" type="range" min={0} max={100} step={5} value={Math.round(audio.musicVolume * 100)} onChange={e => change({ musicVolume: Number(e.target.value) / 100 })} /></label>
      <p className="text-sm text-soft">الموسيقى واقفة كي الصغير يسمع الكلام. تنجّم تسكّر الأصوات الكلّ وتخلّي الكلام وحدو.</p>
    </section>
  );
}
