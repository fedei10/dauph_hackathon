"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useEffectEvent, useLayoutEffect, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Btn, LinkBtn, Pic, cx } from "@/components/ui";
import { takeHandoff } from "@/lib/coach-handoff";
import { SAY } from "@/lib/copy";
import type { Target } from "@/lib/practice";
import { usePracticePlan, useWordTurn } from "@/lib/use-practice";
import { hush, say } from "@/lib/speech";
import { useApp } from "@/lib/store";
import { serverPicture, word, type Gender } from "@/lib/words";

const COUNT = 3;
const SECONDS = 60;
const BACK = "/child/speech-practice";
const mascot = (pose: string) => `/assets/mascots/fahm/${pose}.svg`;

function selectWords(plan: Target[], gender: Gender) {
  const selected = new Map<string, Target>();
  const defaults = ["water", "eat", "play"].map(id => ({ label: word(id, gender).text }));
  for (const t of [...plan, ...defaults]) {
    const label = t.label.trim();
    if (label && !/\s/.test(label) && !selected.has(label)) selected.set(label, t);
    if (selected.size === COUNT) break;
  }
  return [...selected.values()];
}

export default function LiveCoach() {
  const { sessionId } = useAuth();
  return <Session key={sessionId ?? "local"} sessionId={sessionId} />;
}

function Session({ sessionId }: { sessionId?: string | null }) {
  const { ready, words: plan, childId, profileId } = usePracticePlan();
  const { child } = useApp();
  const gender = child!.gender;
  const [rounds, setRounds] = useState<{ words: Target[]; profileId?: string }>();
  const [index, setIndex] = useState(-1);
  const [automatic, setAutomatic] = useState(false);
  const [pass, setPass] = useState<ReturnType<typeof takeHandoff>>(null);
  const [talking, setTalking] = useState(false);
  const finished = index === COUNT;
  const words = rounds?.words ?? (ready ? selectWords(plan, gender) : []);

  // An account's first sync may supply a child ID mid-round. Preserve the
  // selected local words, but never carry a private plan to a different child.
  if (rounds?.profileId && rounds.profileId !== profileId) {
    setRounds(undefined);
    setIndex(-1);
    setAutomatic(false);
  }

  useEffect(() => {
    if (!sessionId || !profileId) return;
    // Claim only when this page is actually shown, never during prefetch.
    const frame = requestAnimationFrame(() => setPass(takeHandoff(profileId, sessionId)));
    return () => cancelAnimationFrame(frame);
  }, [profileId, sessionId]);
  useEffect(() => {
    if (!pass) return;
    const timer = window.setTimeout(() => setPass(null), Math.max(0, pass.expires - Date.now()));
    return () => window.clearTimeout(timer);
  }, [pass]);

  // Next can hide a page in React Activity and restore it later. Never resume
  // a microphone session or leave an unused pass on a cached page.
  useLayoutEffect(() => () => {
    setAutomatic(false);
    setPass(null);
    setRounds(undefined);
    setIndex(-1);
    setTalking(false);
  }, []);

  const allowed = !!pass && pass.childId === childId && pass.sessionId === sessionId;
  function start(live: boolean) {
    if (live && (!allowed || !pass || pass.expires <= Date.now())) return;
    hush();
    setPass(null);
    setRounds({ words, profileId });
    setAutomatic(live);
    setIndex(0);
  }

  async function preview(t: Target) {
    // say() resolves on end or when hush() cuts it off, so the pose always returns to rest.
    await say(t.label, { audioId: t.audio_id, onPlaying: () => setTalking(true) });
    setTalking(false);
  }
  const target = words[index];

  useEffect(() => {
    if (finished) void say(SAY.done, { cue: "complete" });
    return hush;
  }, [finished]);

  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-4 px-5 pt-3 pb-6">
      <ChildBar back={BACK} label="نتعلّم نحكي">
        <h1 className="text-2xl font-bold">نحكي مع فهم</h1>
      </ChildBar>
      {target ? (
        <Round key={index} {...{ childId, gender, index, target, automatic }}
          stopAuto={() => setAutomatic(false)} next={() => setIndex(index + 1)} />
      ) : (
        <>
          <div className="flex flex-1 flex-col items-center justify-center gap-5">
            <Pic src={mascot(finished ? "well-done" : talking && child?.motion ? "speak" : "hello")} className="h-[clamp(8rem,31dvh,18rem)]" />
            <h2 className="text-center text-2xl font-bold">{finished ? SAY.done : "٣ كلمات في ٣ دقايق"}</h2>
            <div className="grid w-full grid-cols-3 gap-3">
              {words.map(t => (
                <button key={t.label} onClick={() => void preview(t)}
                  className="press flex min-w-0 flex-col items-center gap-1 rounded-2xl border-3 border-ink bg-sky-soft p-2 text-xl font-bold shadow-hard-sm">
                  <Pic {...serverPictureProps(t, gender)} className="size-[min(20vw,6rem)]" />
                  <span className="max-w-full break-words">{t.label}</span>
                </button>
              ))}
            </div>
          </div>
          {allowed && (
            <>
              <p className="text-center font-semibold">فهم يحكي، وبعد الميكرو يتحلّ وحدو باش يسمعك.</p>
              <Btn icon="mic" className="h-16 text-xl" onClick={() => start(true)}>نبدأو بالميكرو</Btn>
            </>
          )}
          <Btn tone={allowed ? "plain" : "main"} className="h-16 text-xl" icon="go" disabled={!words.length}
            onClick={() => start(false)}>
            {finished ? "نعاودو" : !words.length ? "نحضّر الكلمات…" : allowed ? "نجرّب بالضغط" : "نبدأو"}
          </Btn>
          {!allowed && (
            <LinkBtn href="/parent/speech" tone="plain" icon="lock" sound="tap">
              الحوار المباشر · موافقة الولي
            </LinkBtn>
          )}
          {finished && <LinkBtn tone="plain" href="/child" sound="tap">نرجع للدار</LinkBtn>}
        </>
      )}
    </main>
  );
}

function serverPictureProps(t: Target, gender: Gender) {
  const { img, pictogramId } = serverPicture({ ...t, glyph: t.glyph ?? null }, gender);
  return { src: img, pictogramId };
}

type RoundProps = {
  childId?: string;
  gender: Gender;
  target: Target;
  index: number;
  automatic: boolean;
  stopAuto: () => void;
  next: () => void;
};

function Round({ childId, gender, target, index, automatic, stopAuto, next }: RoundProps) {
  const { child } = useApp();
  const [remaining, setRemaining] = useState(SECONDS);
  const t = useWordTurn(target, childId, {
    cue: index === 0 ? "activity_start" : "next",
    handsFree: automatic,
    disableAuto: stopAuto,
  });
  const advance = useEffectEvent(next);
  useEffect(() => {
    const end = Date.now() + SECONDS * 1000;
    const clock = window.setInterval(() => {
      const left = Math.ceil((end - Date.now()) / 1000);
      if (left <= 0) advance();
      else setRemaining(left);
    }, 1000);
    return () => window.clearInterval(clock);
  }, []);

  const pose = t.talking && child!.motion ? "speak" : t.busy ? "listen" : t.heard ? "well-done" : "hello";
  const left = remaining + (COUNT - index - 1) * SECONDS;

  return (
    <>
      <div className="flex items-center gap-4 font-bold">
        <span>كلمة {index + 1} من {COUNT}</span>
        <div className="flex flex-1 gap-2" aria-hidden>
          {Array.from({ length: COUNT }, (_, n) => (
            <span key={n} className={cx("h-3 flex-1 rounded-full border-2 border-ink", n < index ? "bg-teal" : n === index ? "bg-sun" : "bg-white")} />
          ))}
        </div>
        <span role="timer" dir="ltr" className="tabular-nums">{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</span>
      </div>
      <div className="flex flex-1 flex-col justify-center gap-4">
        <div className="flex items-center gap-3">
          <Pic src={mascot(pose)} className="w-2/5 max-w-52" />
          <p role="status" className="flex-1 rounded-3xl rounded-ss-sm border-3 border-ink bg-white p-4 text-center text-xl font-bold leading-relaxed">
            {t.message}
          </p>
        </div>
        <button disabled={t.busy || automatic} onClick={t.replay} aria-label={`اسمع الكلمة ${target.label}`}
          className="press flex flex-col items-center justify-center gap-1 rounded-3xl border-3 border-ink bg-sky-soft p-3 shadow-hard">
          <Pic {...serverPictureProps(target, gender)} className="h-[clamp(6rem,22dvh,13rem)] w-full" />
          <span className="max-w-full text-4xl font-bold leading-relaxed break-words">{target.label}</span>
        </button>
      </div>
      <div className="flex flex-col gap-3">
        {t.phase === "recording" ? (
          <Btn tone="danger" icon="mic" onClick={t.finish}>كمّلت</Btn>
        ) : !automatic && (
          <div className="flex flex-wrap gap-3">
            <Btn disabled={t.busy} className="flex-1" tone="sun" icon="sound" onClick={t.replay}>نسمع</Btn>
            {!t.done && (
              <Btn disabled={t.busy} className="flex-1" icon="mic" onClick={t.press}>
                {t.tries ? "نعاود" : childId ? "نحكي" : "سجّل صوتي"}
              </Btn>
            )}
            {t.mine && !t.busy && (
              <Btn tone="plain" className="w-full" icon="sound" onClick={t.playMine}>اسمع صوتي</Btn>
            )}
          </div>
        )}
        {automatic && (
          <Btn tone="plain" icon="off" onClick={t.interrupt}>سكّر الميكرو</Btn>
        )}
        <Btn tone={t.done ? "main" : "plain"} icon="go" onClick={next}>
          {index === COUNT - 1 ? "نوفّيو" : t.done ? "كمّل" : "نعدّي"}
        </Btn>
      </div>
    </>
  );
}
