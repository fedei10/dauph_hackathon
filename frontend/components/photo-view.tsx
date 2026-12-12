"use client";
import { useEffect, useState } from "react";
import { getFile } from "@/lib/files";
import type { Spot } from "@/lib/store";
import { word, type Gender } from "@/lib/words";
import { cx, Pic } from "./ui";

export function usePhoto(id: string) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let made: string | null = null;
    let live = true;
    getFile("photos", id)
      .then((b) => {
        if (b && live) setUrl((made = URL.createObjectURL(b)));
      })
      .catch(() => undefined);
    return () => {
      live = false;
      if (made) URL.revokeObjectURL(made);
    };
  }, [id]);
  return url;
}
/** A photo with words placed on it. Positions are percentages of the picture. */
export function PhotoView({ url, spots, gender, on, onSpot, onPlace }: { url: string; spots: Spot[]; gender: Gender; on?: string | null; onSpot: (s: Spot) => void; onPlace?: (x: number, y: number) => void }) {
  return (
    <div className="relative w-fit max-w-full overflow-hidden rounded-2xl border-3 border-ink" dir="ltr">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={url}
        alt=""
        className="max-h-[68dvh] max-w-full"
        onClick={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          onPlace?.(((e.clientX - r.left) / r.width) * 100, ((e.clientY - r.top) / r.height) * 100);
        }}
      />
      {spots.map((s) => {
        const w = word(s.word, gender);
        return (
          <button
            key={s.id}
            type="button"
            onClick={() => onSpot(s)}
            style={{ left: `${s.x}%`, top: `${s.y}%` }}
            className={cx("absolute flex w-[76px] -translate-1/2 flex-col items-center rounded-2xl border-3 border-ink p-1 text-[15px] font-bold leading-[1.6]", on === s.id ? "bg-sun" : "bg-white")}
          >
            <Pic src={w.img} size={44} />
            <span className="w-full truncate text-center">{w.text}</span>
          </button>
        );
      })}
    </div>
  );
}
