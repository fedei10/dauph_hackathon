"use client";
import { useEffect, useRef, useState } from "react";
import { IconLink, cx, Pic, Tile } from "@/components/ui";
import { Icon } from "@/components/icon";
import { hush, say } from "@/lib/speech";
import { playTap } from "@/lib/activity-audio";
import { log, useApp } from "@/lib/store";
import { customWord, tileWord, pageWords, PAGES, TILE, word, type PageId, type Word } from "@/lib/words";

const LAYOUT = {
  6: "grid-cols-2 grid-rows-3 landscape:grid-cols-3 landscape:grid-rows-2",
  12: "grid-cols-3 grid-rows-4 landscape:grid-cols-4 landscape:grid-rows-3",
  24: "grid-cols-4 grid-rows-6 landscape:grid-cols-6 landscape:grid-rows-4",
};

export default function Talk() {
  const { child, hidden, custom, remote } = useApp();
  const g = child!.gender;
  const grid = child!.grid;
  const [page, setPage] = useState<PageId>("core");
  const [part, setPart] = useState(0);
  const [sentence, setSentence] = useState<Word[]>([]);
  const [last, setLast] = useState<string | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const tapped = useRef({ id: "", at: 0 });
  const end = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    log("board_opened");
    return () => {
      hush();
      log("board_closed");
    };
  }, []);
  useEffect(() => {
    end.current?.scrollIntoView({ inline: "end", block: "nearest" });
  }, [sentence]);

  const mine: (Word | null)[] = custom.map((c) => customWord(c, g));
  const byLabel = new Map<string, string>();
  for (const board of remote?.boards ?? []) {
    const slots: (Word | null)[] = [];
    for (const tile of board.tiles) {
      const p = tile.pictogram;
      if (tile.is_hidden || !p || (!p.image_path && !p.glyph)) continue;
      if (p.image_path) byLabel.set(tile.label, p.id);
      if (board.board_id === remote?.boardId && !p.image_path) continue;
      while (slots.length <= tile.position) slots.push(null);
      slots[tile.position] = tileWord(tile, g);
    }
    // Keep board boundaries aligned to pages, even with local words or gaps.
    if (slots.length) {
      while (mine.length % grid) mine.push(null);
      mine.push(...slots);
    }
  }
  function boardWord(id: string) {
    const w = word(id, g);
    return { ...w, pictogramId: byLabel.get(w.text) };
  }
  const words: (Word | null)[] = page === "mine" ? mine : pageWords(page, grid).map((id) => (hidden.includes(id) ? null : boardWord(id)));
  const parts = Math.max(1, Math.ceil(words.length / grid));
  const shown = words.slice(part * grid, (part + 1) * grid);

  function tap(w: Word, now: number) {
    // A trembling finger often touches twice: the second touch is ignored.
    const pause = child!.touch === "easy" ? 250 : 900;
    if (tapped.current.id === w.id && now - tapped.current.at < pause) return;
    tapped.current = { id: w.id, at: now };
    setLast(w.id);
    setSentence((s) => [...s, w].slice(-8));
    log("tile_tap", { word: w.id, text: w.text });
    void say(w.text);
  }
  async function speak() {
    if (!sentence.length) return;
    setSpeaking(true);
    setLast(null);
    log("sentence_spoken", { text: sentence.map((w) => w.text).join(" "), count: sentence.length });
    await say(sentence.map((w) => w.text));
    setSpeaking(false);
  }
  function erase() {
    hush();
    setSpeaking(false);
    setLast(null);
    playTap();
    if (sentence.length === 1) log("sentence_cleared");
    setSentence((s) => s.slice(0, -1));
  }
  const tabs: { id: PageId; label: string; icon: string }[] = [...PAGES.map((p) => ({ id: p.id, label: p.label, icon: p.icon })), ...(mine.length ? [{ id: "mine" as const, label: "كلماتي", icon: custom[0]?.pic ?? "more" }] : [])];

  return (
    <main className="mx-auto flex h-dvh max-w-5xl flex-col gap-3 px-3 pt-3 pb-2">
      <div className="flex h-20 shrink-0 items-stretch gap-2">
        <IconLink href="/child" icon="home" label="الدار" sound="tap" className="h-full w-12" />
        <div aria-live="polite" className={cx("flex min-w-0 flex-1 items-center rounded-2xl border-3 border-ink ps-2", speaking ? "bg-teal-soft" : "bg-white")}>
          <div className="flex min-w-0 flex-1 items-center gap-1.5 overflow-x-auto [scrollbar-width:none]">
            {sentence.map((w, i) => (
              <span key={i} className={cx("flex h-[62px] w-[54px] shrink-0 flex-col items-center overflow-hidden rounded-lg", TILE[w.cls])}>
                <Pic pictogramId={w.pictogramId} src={w.img} className="min-h-0 w-full flex-1 pt-0.5" />
                <span className="w-full truncate px-0.5 text-center text-xs font-bold leading-[1.7]">{w.text}</span>
              </span>
            ))}
            <span ref={end} className="w-px shrink-0" />
          </div>
          {sentence.length > 0 && (
            <button type="button" aria-label="امسح" onClick={erase} className="flex h-full w-12 shrink-0 items-center justify-center">
              <Icon name="erase" size={30} />
            </button>
          )}
        </div>
        <button
          type="button"
          aria-label="احكي"
          onClick={speak}
          className={cx("press flex w-16 shrink-0 md:w-24 items-center justify-center rounded-2xl border-3 border-ink", sentence.length ? "bg-teal shadow-hard-sm" : "bg-white text-soft")}
        >
          <Icon name="sound" size={38} />
        </button>
      </div>

      <div className={cx("grid min-h-0 flex-1 gap-2.5", LAYOUT[grid])}>
        {shown.map((w, i) =>
          w ? <Tile key={w.id} word={w} on={last === w.id} size={grid === 6 ? "lg" : grid === 24 ? "sm" : "md"} onClick={(e) => tap(w, e.timeStamp)} /> : <span key={i} aria-hidden />,
        )}
      </div>

      <nav className="flex h-[68px] shrink-0 items-stretch gap-1">
        {tabs.map((t) => {
          const on = t.id === page;
          return (
            <button
              key={t.id}
              type="button"
              aria-current={on ? "page" : undefined}
              onClick={() => {
                // Pressing the page you are on shows its next words.
                playTap();
                setPart(on ? (part + 1) % parts : 0);
                setPage(t.id);
                setLast(null);
              }}
              className={cx("flex min-w-0 flex-1 flex-col items-center justify-center rounded-xl", on && "bg-sun")}
            >
              <Pic src={word(t.icon, g).img} size={34} />
              <span className="text-xs font-bold leading-[1.6] md:text-sm">{t.label}</span>
              {on && parts > 1 && (
                <span className="flex gap-1" aria-hidden>
                  {Array.from({ length: parts }, (_, i) => (
                    <span key={i} className={cx("size-1.5 rounded-full", i === part ? "bg-ink" : "bg-white")} />
                  ))}
                </span>
              )}
            </button>
          );
        })}
      </nav>
    </main>
  );
}
