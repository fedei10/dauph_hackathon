"use client";
import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Cheer } from "@/components/mascot";
import { Btn, cx, LinkBtn, Pic } from "@/components/ui";
import { Icon } from "@/components/icon";
import { SAY } from "@/lib/copy";
import { recordPick } from "@/lib/sync";
import { makeGame, type Round } from "@/lib/game";
import { hush, say } from "@/lib/speech";
import { getApp } from "@/lib/store";
import { TILE } from "@/lib/words";

function speakPrompt(round: Round) {
  const exercise = round.exercise;
  return exercise ? say(exercise.instruction, undefined, exercise.audio_id) : say([SAY.where, round.target.text]);
}

export default function Play() {
  const { userId, getToken } = useAuth();
  const [game, setGame] = useState(() => makeGame(getApp()));
  const [n, setN] = useState(0);
  const [wrong, setWrong] = useState<string[]>([]);
  const [found, setFound] = useState(false);
  const round = game[n];

  useEffect(() => {
    if (round) void speakPrompt(round);
  }, [round]);
  useEffect(() => hush, []);

  if (!round)
    return (
      <main className="mx-auto flex h-dvh max-w-xl flex-col gap-4 px-5 pt-4 pb-8">
        <ChildBar />
        <div className="flex flex-1 flex-col items-center justify-center gap-6">
          <Cheer />
          <p className="text-3xl font-bold">برافو!</p>
        </div>
        <Btn
          className="h-16 text-xl"
          icon="again"
          onClick={() => {
            setGame(makeGame(getApp()));
            setN(0);
          }}
        >
          نلعب زادة
        </Btn>
        <LinkBtn href="/child" tone="plain" className="h-16 text-xl">
          يزّي
        </LinkBtn>
      </main>
    );

  const { target, choices } = round;
  // After two misses only the answer stays, so the child always ends on a success.
  const help = wrong.length >= Math.min(2, choices.length - 1);
  function pick(id: string) {
    if (found || wrong.includes(id)) return;
    recordPick(round, [...wrong, id], getToken, userId);
    if (id === target.id) {
      setFound(true);
      void say([target.text, SAY.bravo]);
    } else {
      const next = [...wrong, id];
      setWrong(next);
      void say(next.length >= Math.min(2, choices.length - 1) ? [SAY.here, target.text] : SAY.tryAgain);
    }
  }
  return (
    <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-5 px-5 pt-4 pb-8">
      <ChildBar>
        <div className="flex justify-end gap-2" role="status" aria-label={`${n + 1} / ${game.length}`}>
          {game.map((_, i) => (
            <span key={i} className={cx("size-4 rounded-full border-3 border-ink", i < n ? "bg-ink" : i === n ? "bg-sun" : "bg-white")} />
          ))}
        </div>
      </ChildBar>
      <button type="button" onClick={() => speakPrompt(round)} className="flex min-h-20 items-center justify-center gap-4 text-3xl font-bold leading-normal">
        <Icon name="sound" size={38} />
        {round.exercise?.instruction ?? `وين «${target.text}»؟`}
      </button>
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
              {found && c.id === target.id && (
                <span className="absolute top-3 right-3 flex size-12 items-center justify-center rounded-full border-3 border-ink bg-teal">
                  <Icon name="check" size={28} />
                </span>
              )}
            </button>
          );
        })}
      </div>
      <Btn
        className={cx("h-16 text-xl", !found && "invisible")}
        onClick={() => {
          setFound(false);
          setWrong([]);
          setN(n + 1);
        }}
      >
        كمّل
      </Btn>
    </main>
  );
}
