"use client";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/icon";
import { cx, Pic } from "@/components/ui";
import { BOARD, meaning, type Copy, type Lang } from "@/lib/landing/copy";
import { hush, say } from "@/lib/speech";
import { TILE, word, type Word } from "@/lib/words";

/** The page speaks with Yasmin: every word shown here has her recording in public/audio/yasmin. */
const voice = "yasmin";

/** One ready-made sentence. The words light up as they are said. */
export function Sentence({ ids, label, lang }: { ids: string[]; label: string; lang: Lang }) {
  const turn = useRef(0);
  const [now, setNow] = useState(-1);
  useEffect(() => hush, []);
  async function speak() {
    const mine = ++turn.current;
    await say(ids.map((id) => word(id).text), { voice, on: setNow });
    if (mine === turn.current) setNow(-1);
  }
  return (
    <div dir="rtl" className="flex w-full max-w-md items-stretch gap-2.5">
      <div className="grid min-w-0 flex-1 grid-cols-3 gap-2 rounded-2xl border-3 border-ink bg-white p-2">
        {ids.map((id, i) => {
          const w = word(id);
          return (
            <span key={id} className={cx("land-tile flex min-w-0 flex-col items-center rounded-xl p-1.5", now === i ? "land-said bg-sun" : TILE[w.cls])}>
              <Pic src={w.img} size={72} className="h-14 w-full sm:h-18" />
              <span lang="aeb" className="text-lg font-bold leading-[1.6]">{w.text}</span>
              {lang !== "ar" && <span lang={lang} dir="ltr" className="text-center text-sm leading-tight">{meaning(id, lang)}</span>}
            </span>
          );
        })}
      </div>
      <button
        type="button"
        aria-label={label}
        onClick={speak}
        className={cx("press flex w-18 shrink-0 items-center justify-center rounded-2xl border-3 border-ink bg-sun shadow-hard-sm", now >= 0 && "land-loud")}
      >
        <Icon name="sound" size={38} />
      </button>
    </div>
  );
}

/** The child's board, to try on the page. Nothing is saved. */
export function Board({ lang, t }: { lang: Lang; t: Copy["demo"] }) {
  const [page, setPage] = useState(0);
  const [sentence, setSentence] = useState<Word[]>([]);
  const [last, setLast] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [now, setNow] = useState(-1);
  const turn = useRef(0);
  useEffect(() => hush, []);

  function tap(w: Word) {
    turn.current++;
    setNow(-1);
    setSpeaking(false);
    setLast(w.id);
    setSentence((s) => [...s, w].slice(-5));
    void say(w.text, { voice });
  }
  async function speak() {
    if (!sentence.length) return;
    const mine = ++turn.current;
    setLast(null);
    setSpeaking(true);
    await say(sentence.map((w) => w.text), { voice, on: setNow });
    if (mine !== turn.current) return;
    setSpeaking(false);
    setNow(-1);
  }
  function erase() {
    turn.current++;
    hush();
    setNow(-1);
    setSpeaking(false);
    setLast(null);
    setSentence((s) => s.slice(0, -1));
  }
  return (
    <div className="mx-auto w-full max-w-md">
      <div dir="rtl" className="flex flex-col gap-2.5 rounded-[2rem] border-3 border-ink bg-paper p-3 sm:p-4">
        <div className="flex h-20 items-stretch gap-2">
          <div role="group" aria-label={t.sentence} className={cx("flex min-w-0 flex-1 items-center rounded-2xl border-3 border-ink ps-2", speaking ? "bg-teal-soft" : "bg-white")}>
            <div aria-live="polite" className="flex min-w-0 flex-1 items-center gap-1 overflow-hidden">
              {sentence.length === 0 && <span lang={lang === "ar" ? "aeb" : lang} className="px-1 text-[15px] leading-snug text-soft">{t.empty}</span>}
              {sentence.map((w, i) => (
                <span key={i} className={cx("land-pop flex h-[62px] min-w-0 max-w-[54px] flex-1 flex-col items-center overflow-hidden rounded-lg transition-colors", now === i ? "bg-sun" : TILE[w.cls])}>
                  <Pic src={w.img} className="min-h-0 w-full flex-1 pt-0.5" />
                  <span lang="aeb" className="w-full truncate px-0.5 text-center text-xs font-bold leading-[1.7]">{w.text}</span>
                </span>
              ))}
            </div>
            {sentence.length > 0 && (
              <button type="button" aria-label={t.erase} onClick={erase} className="flex h-full w-11 shrink-0 items-center justify-center">
                <Icon name="erase" size={28} />
              </button>
            )}
          </div>
          <button
            type="button"
            aria-label={t.speak}
            onClick={speak}
            disabled={!sentence.length}
            className={cx("press flex w-16 shrink-0 items-center justify-center rounded-2xl border-3 border-ink", sentence.length ? "bg-teal shadow-hard-sm" : "bg-white text-soft")}
          >
            <Icon name="sound" size={36} />
          </button>
        </div>
        <div key={page} className="grid grid-cols-3 gap-2">
          {BOARD[page].words.map((id, i) => {
            const w = word(id);
            const sub = meaning(id, lang);
            return (
              <button
                key={id}
                type="button"
                onClick={() => tap(w)}
                style={{ animationDelay: `${i * 25}ms` }}
                className={cx("land-pop flex min-w-0 flex-col items-center rounded-2xl border-3 border-ink p-1.5 transition-[scale] active:scale-95", last === id ? "bg-sun" : TILE[w.cls])}
              >
                <Pic src={w.img} size={80} className="h-16 w-full sm:h-19" />
                <span lang="aeb" className="w-full truncate text-center text-[17px] font-bold leading-[1.6]">{w.text}</span>
                {sub && <span lang={lang} dir="ltr" className="w-full text-center text-[13px] leading-tight">{sub}</span>}
              </button>
            );
          })}
        </div>
        <div role="group" aria-label={t.pages} className="flex gap-1">
          {BOARD.map((b, i) => (
            <button
              key={b.id}
              type="button"
              aria-pressed={i === page}
              onClick={() => {
                setPage(i);
                setLast(null);
              }}
              className={cx("flex min-w-0 flex-1 flex-col items-center rounded-xl py-1.5 transition-colors", i === page && "bg-sun")}
            >
              <Pic src={word(b.icon).img} size={34} />
              <span lang={lang === "ar" ? "aeb" : lang} className="text-sm font-bold leading-[1.6]">{b.label[lang]}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
