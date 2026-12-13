"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import type { Effect } from "./activity-audio";
import { api } from "./api";
import { SAY } from "./copy";
import { assessWord, feedback, REPLAY, TRIES_BEFORE_MOVING_ON, type Outcome, type Target } from "./practice";
import { record } from "./recorder";
import { hush, say } from "./speech";
import { getApp, useApp } from "./store";

/** An empty plan still allows the linked child to practise built-in words. */
export function usePracticePlan() {
  const { getToken, userId, isLoaded } = useAuth();
  const { ownerId, remote } = useApp();
  const id = userId && ownerId === userId ? remote?.childId : undefined;
  const [loaded, setLoaded] = useState<{ id: string; words: Target[] | null }>();
  useEffect(() => {
    if (!id) return;
    let active = true;
    async function load(childId: string) {
      const words = navigator.onLine
        ? await api<Target[]>(getToken, `/speech/practice/${childId}`).catch(() => null)
        : null;
      if (active) setLoaded({ id: childId, words });
    }
    const refresh = () => void load(id);
    refresh();
    window.addEventListener("online", refresh);
    return () => { active = false; window.removeEventListener("online", refresh); };
  }, [id, getToken]);
  const ready = isLoaded && (!id || loaded?.id === id);
  const words = loaded?.id === id ? loaded?.words : null;
  return { ready, words: words ?? [], childId: words ? id : undefined, profileId: id };
}

type Phase = "ready" | "permission" | "recording" | "checking" | "denied" | "error" | "local";

/** One instance per word. A new action cancels pending playback and recording,
 * including a permission prompt that resolves after the child has moved on. */
export function useWordTurn(target: Target, childId: string | undefined, {
  cue, handsFree = false, disableAuto,
}: { cue: "select" | "activity_start" | "next"; handsFree?: boolean; disableAuto?: () => void }) {
  const { getToken, userId } = useAuth();
  const [phase, setPhase] = useState<Phase>("ready");
  const [talking, setTalking] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [tries, setTries] = useState(0);
  const [mine, setMine] = useState<Blob>();
  const stop = useRef<() => void>(undefined);
  const turn = useRef(0);
  const heard = outcome === "recognized";
  const done = heard || tries >= TRIES_BEFORE_MOVING_ON;
  const busy = phase === "recording" || phase === "checking" || phase === "permission";

  function cancel() {
    ++turn.current;
    hush();
    stop.current?.();
    stop.current = undefined;
  }

  function interrupt() {
    cancel();
    setTalking(false);
    setPhase("ready");
    disableAuto?.();
  }

  function playMine() {
    if (!mine || busy) return;
    cancel();
    setTalking(false);
    const url = URL.createObjectURL(mine);
    const player = new Audio(url);
    function cleanup() {
      URL.revokeObjectURL(url);
      if (stop.current === pause) stop.current = undefined;
    }
    function pause() { player.pause(); cleanup(); }
    stop.current = pause;
    player.onended = player.onerror = cleanup;
    void player.play().catch(cleanup);
  }

  // Await the cue and the entire prompt before opening the microphone.
  async function model(id: number, parts: string[], effect?: Effect) {
    for (const [index, text] of parts.entries()) {
      if (turn.current !== id) return;
      await say(text, {
        cue: index === 0 ? effect : undefined,
        audioId: text === target.label ? target.audio_id : undefined,
        onPlaying: () => { if (turn.current === id) setTalking(true); },
      });
      if (turn.current === id) setTalking(false);
    }
  }

  function replay() {
    cancel();
    setTalking(false);
    void model(turn.current, [target.label]);
  }

  async function listen(id: number, automatic: boolean) {
    // Keep the profile and the permission to upload fixed for this attempt.
    let count = tries;
    while (id === turn.current && !document.hidden) {
      setOutcome(null);
      setMine(undefined);
      setPhase("permission");
      const capture = await record(5000, automatic).catch(() => null);
      if (!capture) {
        if (turn.current === id) {
          setPhase("denied");
          disableAuto?.();
        }
        return;
      }
      if (id !== turn.current) capture.stop();
      else {
        stop.current = capture.stop;
        setPhase("recording");
      }
      const audio = await capture.result.catch(() => null);
      if (id !== turn.current) return;
      stop.current = undefined;
      if (!audio?.size) {
        setPhase("error");
        disableAuto?.();
        return;
      }
      setMine(audio);
      const app = getApp();
      if (!childId || userId !== app.ownerId || childId !== app.remote?.childId || !navigator.onLine) {
        setPhase("local");
        disableAuto?.();
        await model(id, [target.label]);
        return;
      }

      setPhase("checking");
      const result = await assessWord(getToken, childId, target, audio).catch(() => null);
      if (id !== turn.current) return;
      if (!result) {
        setPhase("error");
        disableAuto?.();
        return;
      }
      const answer = result.outcome;
      setOutcome(answer);
      setTries(++count);
      setPhase("ready");
      const again = answer !== "recognized" && count < TRIES_BEFORE_MOVING_ON;
      const prompt = [feedback(answer)];
      if (REPLAY.includes(answer)) prompt.push(target.label);
      if (!again && answer !== "recognized") prompt.push(SAY.moveOn);
      await model(id, prompt, answer === "recognized" ? "correct" : "try_again");
      if (!automatic || !again) return;
    }
  }

  function press() {
    if (busy || done) return;
    cancel();
    setTalking(false);
    void listen(turn.current, false);
  }

  const begin = useEffectEvent(async () => {
    const id = ++turn.current;
    await model(id, [target.label, SAY.tryToSay], cue);
    if (handsFree && childId && turn.current === id) await listen(id, true);
  });
  const hide = useEffectEvent(() => { if (document.hidden) interrupt(); });
  useEffect(() => {
    void begin();
    document.addEventListener("visibilitychange", hide);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      cancel();
    };
  }, []);

  const message = phase === "denied" ? "الميكرو مسكّر. حلّو من إعدادات المتصفّح وعاود جرّب."
    : phase === "local" ? "اسمع صوتك وقارنو بالكلمة"
    : phase === "error" ? "ما نجّمتش نثبت، نعاودو؟"
    : phase === "permission" ? "نستناو الميكرو…"
    : phase === "recording" ? "نسمع فيك…"
    : phase === "checking" ? "لحظة برك…"
    : outcome ? feedback(outcome)
    : childId ? SAY.tryToSay : "سجّل صوتك واسمعو. التثبّت يلزمو حساب وأنترنات.";
  return { phase, message, heard, done, busy, talking, tries, mine, press, playMine, replay, interrupt, finish: () => stop.current?.() };
}
