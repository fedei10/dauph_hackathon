"use client";

import { useLayoutEffect, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Cheer } from "@/components/mascot";
import { Btn, LinkBtn, Pic, Tile } from "@/components/ui";
import { playTap } from "@/lib/activity-audio";
import { SAY } from "@/lib/copy";
import type { Target } from "@/lib/practice";
import { useApp } from "@/lib/store";
import { usePracticePlan, useWordTurn } from "@/lib/use-practice";
import { serverPicture, word, type Gender, type Word } from "@/lib/words";

const OFFLINE_WORDS = [
  "water", "eat", "drink", "help", "more", "yes", "no", "mama", "baba", "toilet", "bread", "play",
];

function picture(t: Target, gender: Gender): Word {
  return {
    id: t.label, text: t.label, cls: "things",
    ...serverPicture({ ...t, glyph: t.glyph ?? null }, gender),
  };
}

export default function SpeechPractice() {
  const { child } = useApp();
  const gender = child!.gender;
  const { ready, words, childId, profileId } = usePracticePlan();
  // A late sync can enable checking, but must never change a word mid-attempt.
  const [selection, select] = useState<{ list: Target[]; index: number; profileId?: string; cue: "select" | "next" }>();
  // Drop the attempt, including its in-memory playback, on navigation.
  useLayoutEffect(() => () => select(undefined), []);
  if (selection && (!selection.profileId || selection.profileId === profileId)) {
    const { list, index } = selection;
    return (
      <PracticeWord key={index} target={list[index]} childId={childId} cue={selection.cue}
        back={() => { playTap(); select(undefined); }}
        skip={() => select(list.length > 1 ? { ...selection, index: (index + 1) % list.length, cue: "next" } : undefined)} />
    );
  }
  const targets = words.length ? words : OFFLINE_WORDS.map(id => ({ label: word(id, gender).text }));
  return (
    <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-4 px-5 pt-4 pb-6">
      <ChildBar>
        <h1 className="text-3xl font-bold leading-[1.7]">نتعلّم نحكي</h1>
      </ChildBar>
      <LinkBtn href="/child/live-coach" tone="sun" sound="select">
        <Pic src="/assets/mascots/fahm/hello.svg" size={54} />
        نحكي مع فهم · ٣ دقايق
      </LinkBtn>
      <p className="text-center text-lg font-semibold">اختار كلمة، اسمعها وبعد اضغط واحكي</p>
      {!ready ? <p className="m-auto text-xl text-soft">نحضّر الكلمات…</p> : (
        <div className="grid min-h-0 flex-1 auto-rows-[9rem] grid-cols-3 gap-3 overflow-y-auto pb-2 md:grid-cols-4">
          {targets.map((t, i) => (
            <Tile key={t.label} word={picture(t, gender)} onClick={() => select({ list: targets, index: i, profileId, cue: "select" })} />
          ))}
        </div>
      )}
    </main>
  );
}

function PracticeWord({ target, childId, cue, back, skip }: {
  target: Target; childId?: string; cue: "select" | "next"; back: () => void; skip: () => void;
}) {
  const { child } = useApp();
  const pic = picture(target, child!.gender);
  const t = useWordTurn(target, childId, { cue });
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-4 px-5 pt-4 pb-6">
      <ChildBar>
        <div className="flex justify-end">
          <Btn tone="plain" icon="grid" className="min-h-12 text-base" onClick={back}>كلمة أخرى</Btn>
        </div>
      </ChildBar>
      <button type="button" disabled={t.busy} onClick={t.replay} aria-label="اسمع الكلمة"
        className="flex min-h-40 flex-1 flex-col items-center justify-center gap-2 rounded-3xl border-3 border-ink bg-sky-soft p-4 shadow-hard">
        {t.heard ? <Cheer size={150} /> : (
          <Pic pictogramId={pic.pictogramId} src={pic.img} className="h-[clamp(6rem,26dvh,18rem)] w-full" />
        )}
        <span className="max-w-full text-5xl font-bold leading-[1.6] break-words">{target.label}</span>
      </button>
      <Btn tone="sun" icon="sound" className="h-16 text-xl" disabled={t.busy} onClick={t.replay}>اسمع الكلمة</Btn>
      {t.phase === "recording" ? (
        <Btn tone="danger" icon="mic" className="h-20 animate-pulse text-xl" onClick={t.finish}>
          نسمع فيك… اضغط كي تكمّل
        </Btn>
      ) : (
        <>
          <p role="status" className="text-center text-xl font-bold leading-relaxed">{t.message}</p>
          {t.done && !t.heard && <p className="text-center text-lg text-soft">{SAY.moveOn}</p>}
          {!t.busy && (
            <div className="flex gap-3">
              {t.mine && <Btn tone="plain" icon="sound" className="h-16 flex-1" onClick={t.playMine}>اسمع صوتي</Btn>}
              {!t.done && <Btn icon="mic" className="h-16 flex-1 text-xl" onClick={t.press}>{t.mine ? "نعاود" : "اضغط واحكي"}</Btn>}
            </div>
          )}
        </>
      )}
      <Btn tone={t.done ? "main" : "plain"} icon="go" className="h-16 text-xl" onClick={skip}>
        {t.heard ? "كمّل" : "نعدّي"}
      </Btn>
    </main>
  );
}
