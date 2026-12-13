"use client";
import Link from "next/link";
import { useEffect } from "react";
import { Peek } from "@/components/mascot";
import { cx, IconLink, Pic } from "@/components/ui";
import { lock } from "@/lib/pin";
import { MusicToggle, useActivityAudio } from "@/components/activity-audio";
import { playTap } from "@/lib/activity-audio";
import { useApp } from "@/lib/store";
import { word } from "@/lib/words";

export default function ChildHome() {
  const { child, photos } = useApp();
  const g = child!.gender;
  // Coming back to the child always closes the adult area.
  useEffect(() => lock(), []);
  const audio = useActivityAudio("gentle_play");
  const doors = [
    { href: "/child/day", label: "نهاري", pic: "wake", bg: "bg-sun" },
    { href: "/child/play", label: "نلعب", pic: "ball", bg: "bg-sky" },
    { href: "/child/stories", label: "حكاياتي", pic: "book", bg: "bg-pink" },
    { href: "/child/speech-practice", label: "نتعلّم نحكي", pic: "teacher", bg: "bg-teal-soft" },
    ...(photos.length ? [{ href: "/child/photos", label: "تصاوري", pic: "home", bg: "bg-lilac" }] : []),
  ];
  const cols = doors.length === 5 ? "grid-cols-5" : "grid-cols-4";
  return (
    <main className="relative mx-auto flex h-dvh max-w-4xl flex-col gap-5 px-5 pt-4 pb-5">
      <div className="flex h-12 shrink-0 justify-between">
        <IconLink href="/parent" icon="lock" label="فضاء الوالدين" className="text-soft" sound="tap" />
        <MusicToggle control={audio} />
      </div>
      <Link href="/child/talk" onClick={() => playTap("select")} className="press flex min-h-0 flex-[1.5] flex-col items-center justify-center rounded-3xl border-3 border-ink bg-teal p-4 shadow-hard">
        <Pic src={word("hello", g).img} className="min-h-0 w-full flex-1" />
        <span className="text-4xl font-bold leading-[1.7]">نحكي</span>
      </Link>
      <nav className={cx("grid shrink-0 gap-3", cols)}>
        {doors.map((d) => (
          <Link key={d.href} href={d.href} onClick={() => playTap("select")} className="flex flex-col items-center gap-1">
            <span className={cx("press flex aspect-square w-full max-w-40 items-center justify-center rounded-3xl border-3 border-ink p-3 shadow-hard-sm", d.bg)}>
              <Pic src={word(d.pic, g).img} className="size-full" />
            </span>
            <span className={cx("text-center font-bold leading-[1.8]", doors.length === 5 ? "text-sm" : "text-base")}>{d.label}</span>
          </Link>
        ))}
      </nav>
      <div className="relative -mb-5 h-32 shrink-0">
        <div className="absolute inset-0 -mx-5 [clip-path:inset(-60px_-100vw_0)]">
        <Peek side="end" size={190} within={896} className="-top-2" />
        </div>
      </div>
    </main>
  );
}
