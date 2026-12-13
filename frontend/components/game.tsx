"use client";
import { useAuth } from "@clerk/nextjs";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { MusicToggle, useActivityAudio } from "./activity-audio";
import { ChildBar } from "./child-bar";
import { Icon } from "./icon";
import { Cheer } from "./mascot";
import { Btn, cx, LinkBtn, Pic } from "./ui";
import { playEffect, type Effect } from "@/lib/activity-audio";
import { SAY } from "@/lib/copy";
import type { Round } from "@/lib/game";
import { closeEyes, FRAME, inFrame, look } from "@/lib/show";
import { hush, say } from "@/lib/speech";
import { getApp } from "@/lib/store";
import { recordPick } from "@/lib/sync";
import { TILE } from "@/lib/words";

const GO = "h-16 shrink-0 text-xl";
/** A few questions one after the other, then a cheer. */
export function Game({ make }: { make: () => Round[] }) {
  const [game, setGame] = useState(make);
  const [n, setN] = useState(0);
  // Camera questions that became picture questions: no object around, or no camera.
  const [plain, setPlain] = useState(-1);
  const round = game[n];
  // Lessons from the server have their own music.
  const audio = useActivityAudio(round ? (game.some((r) => r.exercise) ? "picture_matching" : "gentle_play") : null);
  useEffect(
    () => () => {
      hush();
      closeEyes();
    },
    [],
  );
  if (!round)
    return (
      <main className="mx-auto flex h-dvh max-w-xl flex-col gap-4 px-5 pt-4 pb-8">
        <ChildBar />
        <div className="flex flex-1 flex-col items-center justify-center gap-6">
          <Cheer />
          <p className="text-3xl font-bold">برافو!</p>
        </div>
        <Btn
          className={GO}
          icon="again"
          onClick={() => {
            setGame(make());
            setPlain(-1);
            setN(0);
          }}
        >
          نلعب زادة
        </Btn>
        <LinkBtn href="/child" tone="plain" sound="tap" className={GO}>
          يزّي
        </LinkBtn>
      </main>
    );
  const next = () => {
    if (n + 1 === game.length) {
      hush();
      void playEffect("complete");
    }
    setN(n + 1);
  };
  const cue = n === 0 ? "activity_start" : "next";
  return (
    <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-5 px-5 pt-4 pb-8">
      <ChildBar>
        <div className="flex items-center justify-end gap-2">
          <MusicToggle control={audio} />
          <div className="flex justify-end gap-2" role="status" aria-label={`${n + 1} / ${game.length}`}>
            {game.map((_, i) => (
              <span key={i} className={cx("size-4 rounded-full border-3 border-ink", i < n ? "bg-ink" : i === n ? "bg-sun" : "bg-white")} />
            ))}
          </div>
        </div>
      </ChildBar>
      {round.show && plain !== n ? <ShowRound key={n} round={round} cue={cue} onNext={next} onSkip={() => setPlain(n)} /> : <PickRound key={n} round={round} cue={plain === n ? undefined : cue} onNext={next} />}
    </main>
  );
}

function Ask({ onSay, label }: { onSay: () => void; label: string }) {
  return (
    <button type="button" onClick={onSay} className="flex min-h-20 shrink-0 items-center justify-center gap-4 text-3xl font-bold leading-normal">
      <Icon name="sound" size={38} />
      {label}
    </button>
  );
}
const Done = () => (
  <span className="absolute top-3 right-3 flex size-12 items-center justify-center rounded-full border-3 border-ink bg-teal">
    <Icon name="check" size={28} />
  </span>
);

/** A lesson from the server has its own instruction and recording. */
const askPick = ({ exercise, target }: Round, cue?: Effect) =>
  exercise ? say(exercise.instruction, { audioId: exercise.audio_id, cue }) : say([SAY.where, target.text], { cue });

function PickRound({ round, cue, onNext }: { round: Round; cue?: Effect; onNext: () => void }) {
  const { target, choices } = round;
  const { userId, getToken } = useAuth();
  const [wrong, setWrong] = useState<string[]>([]);
  const [found, setFound] = useState(false);
  useEffect(() => {
    void askPick(round, cue);
  }, [round, cue]);
  // After two misses only the answer stays, so the child always ends on a success.
  const help = wrong.length >= Math.min(2, choices.length - 1);
  function pick(id: string) {
    if (found || wrong.includes(id)) return;
    recordPick(round, [...wrong, id], getToken, userId);
    if (id === target.id) {
      setFound(true);
      void say([target.text, SAY.bravo], { cue: "correct" });
    } else {
      const next = [...wrong, id];
      setWrong(next);
      void say(next.length >= Math.min(2, choices.length - 1) ? [SAY.here, target.text] : SAY.tryAgain, { cue: "try_again" });
    }
  }
  return (
    <>
      <Ask onSay={() => askPick(round)} label={round.exercise?.instruction ?? `وين «${target.text}»؟`} />
      <div className={cx("grid min-h-0 flex-1 gap-4", choices.length === 2 ? "grid-rows-2 landscape:grid-cols-2 landscape:grid-rows-1" : "grid-cols-2 grid-rows-2")}>
        {choices.map((c) => {
          const out = wrong.includes(c.id) || (found && c.id !== target.id);
          const light = c.id === target.id && (found || help);
          return (
            <button
              key={c.id}
              type="button"
              aria-label={c.text}
              disabled={out}
              onClick={() => pick(c.id)}
              className={cx("relative flex min-h-0 items-center justify-center rounded-3xl border-3 p-4 transition-opacity", out ? "border-dashed border-soft opacity-30" : "border-ink", light ? "bg-sun" : TILE[c.cls])}
            >
              <Pic pictogramId={c.pictogramId} src={c.img} className="size-full" />
              {found && c.id === target.id && <Done />}
            </button>
          );
        })}
      </div>
      <Btn className={cx(GO, !found && "invisible")} onClick={onNext}>
        كمّل
      </Btn>
    </>
  );
}

/** The child shows the real object. Nothing here ever says "wrong": after a while the pictures come instead. */
function ShowRound({ round: { target }, cue, onNext, onSkip }: { round: Round; cue: Effect; onNext: () => void; onSkip: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [live, setLive] = useState<"mirror" | "back" | null>(null);
  const [near, setNear] = useState(false);
  const [found, setFound] = useState(false);
  const skip = useEffectEvent(onSkip);
  const { id, text } = target;
  const [frame] = useState(() => inFrame(id, getApp().show.wide));
  useEffect(() => {
    if (found) return;
    void say([SAY.show, text], { cue });
    return look(video.current!, id, frame, {
      live: (mirror) => setLive(mirror ? "mirror" : "back"),
      near: setNear,
      found: () => {
        setFound(true);
        void say([text, SAY.bravo], { cue: "correct" });
      },
      stop: skip,
    });
  }, [id, text, frame, found, cue]);
  return (
    <>
      <Ask onSay={() => say([SAY.show, text])} label={`${SAY.show} «${text}»`} />
      <div className={cx("relative min-h-0 flex-1 overflow-hidden rounded-3xl border-ink", near || found ? "border-8 bg-sun" : "border-3 bg-sky-soft")}>
        <video ref={video} muted playsInline aria-hidden className={cx("absolute inset-0 size-full object-cover", !live && "invisible", live === "mirror" && "-scale-x-100")} />
        <span className={cx("absolute rounded-2xl", live ? "bottom-3 left-3 size-28 border-3 border-ink bg-white p-2" : "inset-8")}>
          <Pic src={target.img} className="size-full" />
        </span>
        {frame && live && !found && (
          <span className="absolute inset-0 flex items-center justify-center [container-type:size]">
            <span className={cx("rounded-3xl border-6 outline-3 outline-ink", near ? "border-sun" : "border-white")} style={{ width: `${FRAME * 100}cqmin`, height: `${FRAME * 100}cqmin` }} />
          </span>
        )}
        {found && <Done />}
      </div>
      {found ? (
        <Btn className={GO} onClick={onNext}>
          كمّل
        </Btn>
      ) : (
        <Btn tone="plain" className={GO} onClick={onSkip}>
          ما عنديش
        </Btn>
      )}
    </>
  );
}
