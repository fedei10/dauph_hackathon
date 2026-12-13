"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Btn, LinkBtn, Pic, cx } from "@/components/ui";
import { api } from "@/lib/api";
import { SAY } from "@/lib/copy";
import { assessWord, feedback, REPLAY, TRIES_BEFORE_MOVING_ON, type Outcome, type Target } from "@/lib/practice";
import { record } from "@/lib/recorder";
import { hush, say } from "@/lib/speech";
import type { Effect } from "@/lib/activity-audio";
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
  const { child, remote, ownerId } = useApp();
  const { userId, isLoaded } = useAuth();
  const childId = userId && userId === ownerId ? remote?.childId : undefined;
  if (!isLoaded) return null;
  return <Session key={childId ?? "local"} childId={childId} gender={child!.gender} />;
}

function Session({ childId, gender }: { childId?: string; gender: Gender }) {
  const { getToken } = useAuth();
  const [words, setWords] = useState<Target[]>([]);
  const [index, setIndex] = useState(-1);
  const [mic, setMic] = useState<"available" | "offline" | "denied">("offline");
  const [talking, setTalking] = useState(false);
  const { child } = useApp();
  const finished = index === COUNT;

  async function preview(t: Target) {
    // say() resolves on end or when hush() cuts it off, so the pose always returns to rest.
    await say(t.label, { audioId: t.audio_id, onPlaying: () => setTalking(true) });
    setTalking(false);
  }
  const target = words[index];

  useEffect(() => {
    let active = true;
    async function load() {
      const plan = childId ? await api<Target[]>(getToken, `/speech/practice/${childId}`).catch(() => null) : null;
      if (!active) return;
      setWords(selectWords(plan ?? [], gender));
      setMic(plan ? "available" : "offline");
    }
    void load();
    return () => { active = false; };
  }, [childId, gender, getToken]);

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
        <Round key={index} {...{ childId, gender, index, target, mic }}
          denyMic={() => setMic("denied")} next={() => setIndex(index + 1)} />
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
          <Btn className="h-16 text-xl" icon="go" disabled={!words.length}
            onClick={() => { hush(); setIndex(0); }}>
            {finished ? "نعاودو" : words.length ? "نبدأو" : "نحضّر الكلمات…"}
          </Btn>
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
  mic: "available" | "offline" | "denied";
  denyMic: () => void;
  next: () => void;
};

function Round({ childId, gender, target, index, mic, denyMic, next }: RoundProps) {
  const { getToken } = useAuth();
  const { child } = useApp();
  const [remaining, setRemaining] = useState(SECONDS);
  const [phase, setPhase] = useState<"ready" | "permission" | "recording" | "checking" | "error">("ready");
  const [talking, setTalking] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [tries, setTries] = useState(0);
  const stop = useRef<() => void>(undefined);
  // Invalidate delayed speech, permission and assessment callbacks on skip or timeout.
  const turn = useRef(0);
  const heard = outcome === "recognized";
  const done = heard || tries >= TRIES_BEFORE_MOVING_ON;
  const busy = phase === "permission" || phase === "recording" || phase === "checking";

  // No music here: the microphone must hear the child. A sound can start what is said, never a recording.
  async function speak(parts: string[], cue?: Effect) {
    const id = ++turn.current;
    for (const [i, part] of parts.entries()) {
      await say(part, {
        cue: i === 0 ? cue : undefined,
        audioId: part === target.label ? target.audio_id : undefined,
        onPlaying: () => { if (id === turn.current) setTalking(true); },
      });
      if (turn.current !== id) return;
      setTalking(false);
    }
  }

  const introduce = useEffectEvent(() => {
    void speak(mic === "available" ? [target.label, SAY.tryToSay] : [target.label], index === 0 ? "activity_start" : "next");
  });
  const advance = useEffectEvent(next);
  useEffect(() => {
    const end = Date.now() + SECONDS * 1000;
    introduce();
    const clock = window.setInterval(() => {
      const left = Math.ceil((end - Date.now()) / 1000);
      if (left <= 0) advance();
      else setRemaining(left);
    }, 1000);
    return () => {
      window.clearInterval(clock);
      turn.current = -1;
      hush();
      stop.current?.();
    };
  }, []);

  async function listen() {
    if (!childId || busy) return;
    const id = ++turn.current;
    hush();
    setTalking(false);
    setOutcome(null);
    setPhase("permission");
    const capture = await record(5000).catch(() => null);
    if (!capture) {
      if (id === turn.current) {
        denyMic();
        setPhase("ready");
      }
      return;
    }
    if (id !== turn.current) capture.stop();
    else {
      stop.current = capture.stop;
      setPhase("recording");
    }
    const { audio, url } = await capture.result;
    URL.revokeObjectURL(url);
    if (id !== turn.current) return;
    stop.current = undefined;
    setPhase("checking");
    try {
      const result = await assessWord(getToken, childId, target, audio);
      if (id !== turn.current) return;
      setPhase("ready");
      setOutcome(result.outcome);
      setTries(tries + 1);
      const prompt = [feedback(result.outcome)];
      if (REPLAY.includes(result.outcome)) prompt.push(target.label);
      if (tries + 1 >= TRIES_BEFORE_MOVING_ON && result.outcome !== "recognized") prompt.push(SAY.moveOn);
      void speak(prompt, result.outcome === "recognized" ? "correct" : "try_again");
    } catch {
      if (id === turn.current) setPhase("error");
    }
  }

  const message = mic === "denied" ? "الميكرو مسكّر، نجّمو نسمعو مع بعضنا"
    : mic === "offline" ? "اسمع الكلمة وعاودها وحدك"
    : phase === "error" ? "ما نجّمتش نثبت، نعاودو؟"
    : phase === "permission" ? "نستناو الميكرو…"
    : phase === "recording" ? "نسمع فيك…"
    : phase === "checking" ? "لحظة برك…"
    : outcome ? feedback(outcome) : SAY.tryToSay;
  const pose = talking && child!.motion ? "speak" : busy ? "listen" : heard ? "well-done" : "hello";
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
            {message}
          </p>
        </div>
        <button disabled={busy} onClick={() => void speak([target.label])} aria-label={`اسمع الكلمة ${target.label}`}
          className="press flex flex-col items-center justify-center gap-1 rounded-3xl border-3 border-ink bg-sky-soft p-3 shadow-hard">
          <Pic {...serverPictureProps(target, gender)} className="h-[clamp(6rem,22dvh,13rem)] w-full" />
          <span className="max-w-full text-4xl font-bold leading-relaxed break-words">{target.label}</span>
        </button>
      </div>
      <div className="flex flex-col gap-3">
        {phase === "recording" ? (
          <Btn tone="danger" icon="mic" onClick={() => stop.current?.()}>كمّلت</Btn>
        ) : (
          <div className={cx("grid gap-3", mic === "available" && !done && "grid-cols-2")}>
            <Btn disabled={busy} tone="sun" icon="sound" onClick={() => void speak([target.label])}>نسمع</Btn>
            {mic === "available" && !done && (
              <Btn disabled={busy} icon="mic" onClick={listen}>{tries ? "نعاود" : "نحكي"}</Btn>
            )}
          </div>
        )}
        <Btn tone={done ? "main" : "plain"} icon="go" onClick={next}>
          {index === COUNT - 1 ? "نوفّيو" : done ? "كمّل" : "نعدّي"}
        </Btn>
      </div>
    </>
  );
}
