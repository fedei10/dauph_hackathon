"use client";
import { useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Game } from "@/components/game";
import { cx, Pic } from "@/components/ui";
import { makeGame, makeShowGame } from "@/lib/game";
import { atHome } from "@/lib/show";
import { getApp, useApp } from "@/lib/store";
import { word } from "@/lib/words";

const pictures = () => makeGame(getApp());
const objects = () => makeShowGame(getApp());

export default function Play() {
  const { show, child } = useApp();
  const home = atHome(show);
  // Without the camera there is only one game: nothing to choose.
  const [make, setMake] = useState<"pictures" | "objects" | null>(show.on && home.length ? null : "pictures");
  if (make) return <Game make={make === "objects" ? objects : pictures} />;
  const pic = (id: string) => word(id, child!.gender).img;
  return (
    <main className="mx-auto flex h-dvh max-w-3xl flex-col gap-5 px-5 pt-4 pb-8">
      <ChildBar />
      {(
        [
          ["pictures", "نلقى التصويرة", "where", "bg-sky"],
          ["objects", "نورّي حاجة", home[0], "bg-pink"],
        ] as const
      ).map(([id, label, img, bg]) => (
        <button key={id} type="button" onClick={() => setMake(id)} className={cx("press flex min-h-0 flex-1 flex-col items-center justify-center rounded-3xl border-3 border-ink p-4 shadow-hard", bg)}>
          <Pic src={pic(img)} className="min-h-0 w-full flex-1" />
          <span className="text-3xl font-bold leading-[1.7]">{label}</span>
        </button>
      ))}
    </main>
  );
}
