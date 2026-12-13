"use client";
/**
 * Speech practice: the child picks a word, hears it in Derja and, only if they want to,
 * says it. The server checks whether it heard the word (never a pronunciation score);
 * "not sure" offers listening again, trying again or moving on — skipping costs nothing.
 */
import { useAuth } from "@clerk/nextjs";
import { useEffect, useRef, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Cheer } from "@/components/mascot";
import { Btn, LinkBtn, Pic, Tile } from "@/components/ui";
import { api } from "@/lib/api";
import { SAY } from "@/lib/copy";
import { record } from "@/lib/recorder";
import { hush, say } from "@/lib/speech";
import { playTap, type Effect } from "@/lib/activity-audio";
import { useApp } from "@/lib/store";
import { serverPicture, word, type Word } from "@/lib/words";

import { assessWord, feedback, REPLAY, TRIES_BEFORE_MOVING_ON, type Outcome, type Target } from "@/lib/practice";

type Phase = "listen" | "recording" | "checking" | "done";
// Without a connected account the child can still listen; only checking needs the server.
const OFFLINE_WORDS = [
  "water",
  "eat",
  "drink",
  "help",
  "more",
  "yes",
  "no",
  "mama",
  "baba",
  "toilet",
  "bread",
  "play",
];

export default function SpeechPractice() {
  const { getToken } = useAuth();
  const { child, remote } = useApp();
  const g = child!.gender;
  const childId = remote?.childId;
  const [targets, setTargets] = useState<Target[] | null>(null);
  const [n, setN] = useState<number | null>(null);
  const [phase, setPhase] = useState<Phase>("listen");
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [mine, setMine] = useState<string | null>(null);
  const [tries, setTries] = useState(0);
  const [micRefused, setMicRefused] = useState(false);
  // Read each render: the link to the account can arrive after the page opens.
  const micOff = !childId || micRefused;
  const stopRef = useRef<() => void>(undefined);
  const target = n === null ? null : (targets?.[n] ?? null);

  useEffect(() => {
    const local = () =>
      setTargets(OFFLINE_WORDS.map((id) => ({ label: word(id, g).text })));
    if (!childId) return local();
    api<Target[]>(getToken, `/speech/practice/${childId}`).then(
      (t) => (t.length ? setTargets(t) : local()),
      local,
    );
  }, [childId, g, getToken]);
  useEffect(
    () => () => {
      hush();
      stopRef.current?.();
    },
    [],
  );
  useEffect(
    () => () => {
      if (mine) URL.revokeObjectURL(mine);
    },
    [mine],
  );

  const picture = (t: Target): Word => {
    const local = OFFLINE_WORDS.map((id) => word(id, g)).find(
      (w) => w.text === t.label,
    );
    return (
      local ?? {
        id: t.label,
        text: t.label,
        cls: "things",
        ...serverPicture({ ...t, glyph: t.glyph ?? null }, g),
      }
    );
  };
  const listen = (t = target) => t && say(t.label, { audioId: t.audio_id });

  // No music here: the microphone must hear the child, not the music. Sounds play only around the recording.
  function open(i: number, cue: Effect = "select") {
    setN(i);
    setPhase("listen");
    setOutcome(null);
    setMine(null);
    setTries(0);
    void say([targets![i].label, SAY.tryToSay], { cue });
  }
  function skip() {
    hush();
    if (targets && n !== null) open((n + 1) % targets.length, "next");
  }
  async function speak() {
    if (!target || !childId) return;
    hush();
    let rec;
    try {
      rec = await record(5000);
    } catch {
      setMicRefused(true); // permission refused or no microphone: listening still works
      return;
    }
    stopRef.current = rec.stop;
    setPhase("recording");
    try {
      const r = await rec.result;
      setMine(r.url);
      setPhase("checking");
      const res = await assessWord(getToken, childId, target, r.audio);
      setOutcome(res.outcome);
      const t = tries + 1;
      setTries(t);
      const stuck = res.outcome !== "recognized" && t >= TRIES_BEFORE_MOVING_ON;
      void say(
        [
          feedback(res.outcome),
          ...(REPLAY.includes(res.outcome) ? [target.label] : []),
          ...(stuck ? [SAY.moveOn] : []),
        ],
        { cue: res.outcome === "recognized" ? "correct" : "try_again" },
      );
    } catch {
      setOutcome("uncertain");
      void say(SAY.notHeard);
    } finally {
      stopRef.current = undefined;
      setPhase("done");
    }
  }

  if (!target)
    return (
      <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-4 px-5 pt-4 pb-6">
        <ChildBar>
          <h1 className="text-3xl font-bold leading-[1.7]">نتعلّم نحكي</h1>
        </ChildBar>
        <LinkBtn href="/child/live-coach" tone="sun" sound="select">
          <Pic src="/assets/mascots/fahm/hello.svg" size={54} />
          نحكي مع فهم · ٣ دقايق
        </LinkBtn>
        {targets === null ? (
          <p className="m-auto text-xl text-soft">...</p>
        ) : (
          <div className="grid min-h-0 flex-1 auto-rows-[9rem] grid-cols-3 gap-3 overflow-y-auto pb-2 md:grid-cols-4">
            {targets.map((t, i) => (
              <Tile key={t.label} word={picture(t)} onClick={() => open(i)} />
            ))}
          </div>
        )}
      </main>
    );

  const heard = phase === "done" && outcome === "recognized";
  // After a few tries the skip button becomes the main action: moving on is never a failure.
  const stuck = phase === "done" && !heard && tries >= TRIES_BEFORE_MOVING_ON;
  const pic = picture(target);
  return (
    <main className="mx-auto flex h-dvh max-w-xl flex-col gap-4 px-5 pt-4 pb-6">
      <ChildBar>
        <div className="flex justify-end">
          <Btn
            tone="plain"
            icon="grid"
            className="min-h-12 text-base"
            onClick={() => {
              hush();
              playTap();
              setN(null);
            }}
          >
            كلمة أخرى
          </Btn>
        </div>
      </ChildBar>
      <button
        type="button"
        onClick={() => listen()}
        aria-label="اسمع الكلمة"
        className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 rounded-3xl border-3 border-ink bg-sky-soft p-4 shadow-hard"
      >
        {heard ? (
          <Cheer size={170} />
        ) : (
          <Pic
            pictogramId={pic.pictogramId}
            src={pic.img}
            className="min-h-0 w-full flex-1"
          />
        )}
        <span className="text-5xl font-bold leading-[1.6]">{target.label}</span>
      </button>
      <Btn
        tone="sun"
        icon="sound"
        className="h-16 text-xl"
        onClick={() => listen()}
      >
        اسمع الكلمة
      </Btn>

      {phase === "listen" && !micOff && (
        <>
          <p className="text-center text-2xl font-bold leading-[1.7]">
            {SAY.tryToSay}
          </p>
          <Btn icon="mic" className="h-20 text-2xl" onClick={speak}>
            اضغط واحكي
          </Btn>
        </>
      )}
      {phase === "listen" && micOff && (
        <p className="text-center text-lg text-soft">
          نجّم تسمع الكلمة وتعاودها وحدك
        </p>
      )}
      {phase === "recording" && (
        <Btn
          tone="danger"
          icon="mic"
          className="h-20 animate-pulse text-2xl"
          onClick={() => stopRef.current?.()}
        >
          نسمع فيك… اضغط كي تكمّل
        </Btn>
      )}
      {phase === "checking" && (
        <p className="flex h-20 items-center justify-center text-2xl font-bold">
          نسمع فيك…
        </p>
      )}
      {phase === "done" && (
        <>
          <p className="text-center text-2xl font-bold leading-[1.7]">
            {feedback(outcome)}
          </p>
          {stuck && (
            <p className="text-center text-lg text-soft">{SAY.moveOn}</p>
          )}
          <div className="grid grid-cols-2 gap-3">
            {mine && (
              <Btn
                tone="plain"
                icon="sound"
                className="h-16"
                onClick={() => {
                  hush();
                  void new Audio(mine).play();
                }}
              >
                اسمع صوتي
              </Btn>
            )}
            {!heard && (
              <Btn tone="plain" icon="mic" className="h-16" onClick={speak}>
                نعاود
              </Btn>
            )}
          </div>
        </>
      )}

      <Btn
        tone={heard || stuck ? "main" : "plain"}
        icon="go"
        className="h-16 text-xl"
        onClick={skip}
      >
        {heard ? "كمّل" : "نعدّي"}
      </Btn>
    </main>
  );
}
