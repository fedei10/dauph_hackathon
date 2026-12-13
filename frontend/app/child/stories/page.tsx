"use client";
import { useEffect, useRef, useState } from "react";
import { MusicToggle, useActivityAudio } from "@/components/activity-audio";
import { playEffect, playTap, type Effect } from "@/lib/activity-audio";
import { ChildBar } from "@/components/child-bar";
import { Cheer } from "@/components/mascot";
import { Btn, cx, IconBtn, Pic } from "@/components/ui";
import { Icon } from "@/components/icon";
import { hush, say } from "@/lib/speech";
import { STORIES, storyText } from "@/lib/stories";
import { useApp } from "@/lib/store";
import { serverPicture, word } from "@/lib/words";

type View = { id: string; title: string; cover: string | null; pictogramId?: string; pages: { text: string; say: string; pics: string[]; pictogramId?: string; glyph: string | null }[] };
const BG = ["bg-pink-soft", "bg-sky-soft", "bg-sun-soft", "bg-teal-soft"];

export default function Stories() {
  const { child, stories } = useApp();
  const g = child!.gender;
  const all: View[] = [
    ...stories.filter((s) => s.kind !== "routine").map((s) => {
      const pages = s.pages.map((p) => ({ text: p.text, say: p.narration || p.text, pics: [serverPicture(p, g).img], pictogramId: serverPicture(p, g).pictogramId, glyph: p.glyph }));
      return { id: s.id, title: s.title, cover: pages[0]?.pics[0] ?? null, pictogramId: pages[0]?.pictogramId, pages };
    }),
    ...STORIES.map((s) => ({
      id: s.id,
      title: s.title,
      cover: word(s.cover, g).img,
      pages: s.pages.map((p) => ({ text: storyText(p.text, g), say: storyText(p.text, g), pics: p.pics.map((x) => word(x, g).img), glyph: null })),
    })),
  ];
  const [openId, setOpenId] = useState<string | null>(null);
  const [n, setN] = useState(0);
  const story = all.find((s) => s.id === openId);
  const page = story?.pages[n];
  const text = page?.say;
  // The list of stories plays the same quiet music as the pages.
  const audio = useActivityAudio("quiet_story");
  const pendingCue = useRef<Effect | undefined>(undefined);
  useEffect(() => {
    if (text) {
      const cue = pendingCue.current;
      pendingCue.current = undefined;
      void say(text, { cue });
    } else if (openId && pendingCue.current === "complete") {
      pendingCue.current = undefined;
      void playEffect("complete");
    }
    return hush;
  }, [text, openId, n]);

  if (!story)
    return (
      <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-5 px-5 pt-4 pb-8">
        <ChildBar>
          <div className="flex justify-end"><MusicToggle control={audio} /></div>
        </ChildBar>
        <div className="grid gap-5 md:grid-cols-2">
          {all.map((s, i) => (
            <button
              key={s.id}
              type="button"
              onClick={() => {
                pendingCue.current = "activity_start";
                setOpenId(s.id);
                setN(0);
              }}
              className={cx("press flex h-44 items-center gap-4 rounded-3xl border-3 border-ink p-4 text-start shadow-hard-sm", BG[i % 4])}
            >
              {s.cover && <Pic pictogramId={s.pictogramId} src={s.cover} className="h-full w-36" />}
              <span className="flex-1 text-2xl font-bold leading-relaxed">{s.title}</span>
            </button>
          ))}
        </div>
      </main>
    );
  return (
    <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-5 px-5 pt-4 pb-6">
      <header className="flex h-16 shrink-0 items-center gap-4">
        <IconBtn icon="back" label="الحكايات" onClick={() => { playTap(); setOpenId(null); }} className="size-14 border-3 border-ink bg-white" />
        <MusicToggle control={audio} />
        <div className="flex flex-1 gap-2" role="status" aria-label={`${Math.min(n + 1, story.pages.length)} / ${story.pages.length}`}>
          {story.pages.map((_, i) => (
            <span key={i} className={cx("h-3 flex-1 rounded-full border-2 border-ink", i <= n ? "bg-sun" : "bg-white")} />
          ))}
        </div>
      </header>
      {page ? (
        <>
          <div className={cx("flex min-h-0 flex-1 items-center justify-center gap-2 rounded-3xl p-5", BG[n % 4])}>
            {page.pics.length ? page.pics.map((p) => <Pic key={p} pictogramId={page.pictogramId} src={p} className="h-full min-w-0 flex-1" />) : <span className="text-9xl">{page.glyph}</span>}
          </div>
          <button type="button" onClick={() => say(page.say)} className="flex min-h-24 shrink-0 items-center gap-4 text-start text-2xl font-bold leading-relaxed">
            <Icon name="sound" size={36} />
            <span className="flex-1">{page.text}</span>
          </button>
          <div className="flex gap-3">
            {n > 0 && (
              <Btn tone="plain" className="h-16 flex-1 text-xl" onClick={() => { pendingCue.current = "next"; setN(n - 1); }}>
                قبل
              </Btn>
            )}
            <Btn className="h-16 flex-[2] text-xl" onClick={() => { pendingCue.current = n + 1 === story.pages.length ? "complete" : "next"; setN(n + 1); }}>
              مبعد
            </Btn>
          </div>
        </>
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-6">
          <Cheer mood="love" />
          <p className="text-3xl font-bold leading-normal">كمّلنا الحكاية</p>
          <Btn className="h-16 w-full text-xl" onClick={() => { playTap("select"); setOpenId(null); }}>
            حكاية أخرى
          </Btn>
          <Btn tone="plain" icon="again" className="h-16 w-full text-xl" onClick={() => { pendingCue.current = "activity_start"; setN(0); }}>
            نعاودوها
          </Btn>
        </div>
      )}
    </main>
  );
}
