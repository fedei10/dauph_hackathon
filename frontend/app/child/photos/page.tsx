"use client";
import { useEffect, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { PhotoView, usePhoto } from "@/components/photo-view";
import { hush, say } from "@/lib/speech";
import { playEffect } from "@/lib/activity-audio";
import { log, useApp, type PhotoBoard } from "@/lib/store";
import { word } from "@/lib/words";

export default function Photos() {
  const { photos } = useApp();
  useEffect(() => hush, []);
  const [open, setOpen] = useState<string | null>(null);
  const one = photos.length === 1 ? photos[0] : photos.find((p) => p.id === open);
  return (
    <main className="mx-auto flex min-h-dvh max-w-4xl flex-col gap-5 px-5 pt-4 pb-8">
      <ChildBar />
      {one ? <Talking key={one.id} board={one} /> : <div className="grid grid-cols-2 gap-4">{photos.map((p) => <Cover key={p.id} board={p} onOpen={() => { void playEffect("select"); setOpen(p.id); }} />)}</div>}
    </main>
  );
}
function Cover({ board, onOpen }: { board: PhotoBoard; onOpen: () => void }) {
  const url = usePhoto(board.id);
  return (
    <button type="button" onClick={onOpen} className="overflow-hidden rounded-3xl border-3 border-ink bg-white">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <span className="block aspect-square bg-sky-soft">{url && <img src={url} alt="" className="size-full object-cover" />}</span>
      <span className="block text-xl font-bold leading-[2]">{board.title}</span>
    </button>
  );
}
function Talking({ board }: { board: PhotoBoard }) {
  const { child } = useApp();
  const url = usePhoto(board.id);
  const [on, setOn] = useState<string | null>(null);
  if (!url) return null;
  return (
    <div className="flex flex-1 items-center justify-center">
      <PhotoView
        url={url}
        spots={board.spots}
        gender={child!.gender}
        on={on}
        onSpot={(s) => {
          const w = word(s.word, child!.gender);
          setOn(s.id);
          log("tile_tap", { word: w.id, text: w.text });
          void say(w.text);
        }}
      />
    </div>
  );
}
