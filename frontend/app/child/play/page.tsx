"use client";
import { useEffect, useState } from "react";
import { MusicToggle, useActivityAudio } from "@/components/activity-audio";
import { playEffect } from "@/lib/activity-audio";
import { ChildBar } from "@/components/child-bar";
import { Cheer } from "@/components/mascot";
import { Btn, cx, LinkBtn, Pic } from "@/components/ui";
import { Icon } from "@/components/icon";
import { SAY } from "@/lib/copy";
import { makeGame } from "@/lib/game";
import { hush, say } from "@/lib/speech";
import { getApp } from "@/lib/store";
import { TILE } from "@/lib/words";

export default function Play() {
  const [game, setGame] = useState(() => makeGame(getApp()));
  const [n, setN] = useState(0);
  const [wrong, setWrong] = useState<string[]>([]);
  const [found, setFound] = useState(false);
  const round = game[n];
  // Approved personalized exercises use the matching soundtrack; standard games use the playful one.
  const audio = useActivityAudio(round ? (game.some(r => getApp().exercises.some(e => r.target.id.startsWith(`${e.id}-`))) ? "picture_matching" : "gentle_play") : null);

  useEffect(() => {
    if (round) void say([SAY.where, round.target.text], undefined, n === 0 ? "activity_start" : "next");
  }, [round, n]);
  useEffect(() => hush, []);

  if (!round)
    return (
      <main className="mx-auto flex h-dvh max-w-xl flex-col gap-4 px-5 pt-4 pb-8">
        <ChildBar><div className="flex justify-end"><MusicToggle control={audio} /></div></ChildBar>
        <div className="flex flex-1 flex-col items-center justify-center gap-6">
          <Cheer />
          <p className="text-3xl font-bold">برافو!</p>
        </div>
        <Btn
          className="h-16 text-xl"
          icon="again"
          onClick={() => {
            setGame(makeGame(getApp()));
            setFound(false);
            setWrong([]);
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
    if (found) return;
    if (id === target.id) {
      setFound(true);
      void say([target.text, SAY.bravo], undefined, "correct");
    } else if (!wrong.includes(id)) {
      const next = [...wrong, id];
      setWrong(next);
      void say(next.length >= Math.min(2, choices.length - 1) ? [SAY.here, target.text] : SAY.tryAgain, undefined, "try_again");
    }
  }
  return (
    <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-5 px-5 pt-4 pb-8">
      <ChildBar>
        <div className="flex items-center justify-end gap-2"><MusicToggle control={audio} /><div className="flex justify-end gap-2" role="status" aria-label={`${n + 1} / ${game.length}`}>
          {game.map((_, i) => (
            <span key={i} className={cx("size-4 rounded-full border-3 border-ink", i < n ? "bg-ink" : i === n ? "bg-sun" : "bg-white")} />
          ))}
        </div></div>
      </ChildBar>
      <button type="button" onClick={() => say([SAY.where, target.text])} className="flex min-h-20 items-center justify-center gap-4 text-3xl font-bold leading-normal">
        <Icon name="sound" size={38} />
        وين «{target.text}»؟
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
              <Pic src={c.img} className="size-full" />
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
          if (n + 1 === game.length) { hush(); void playEffect("complete"); }
          setN(n + 1);
        }}
      >
        كمّل
      </Btn>
    </main>
  );
}
