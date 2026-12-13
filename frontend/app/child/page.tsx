"use client";
import Link from "next/link";
import { useEffect } from "react";
import { Icon } from "@/components/icon";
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
    ...(photos.length ? [{ href: "/child/photos", label: "تصاوري", pic: "home", bg: "bg-lilac" }] : []),
  ];
  const cols = doors.length === 4 ? "grid-cols-4" : "grid-cols-3";
  return (
    <main className="relative mx-auto flex min-h-dvh max-w-4xl flex-col gap-4 px-5 pt-3 pb-5">
      <div className="flex h-14 shrink-0 justify-between">
        <IconLink href="/parent" icon="lock" label="فضاء الوالدين" className="text-soft" sound="tap" />
        <MusicToggle control={audio} />
      </div>
      <Link href="/child/talk" onClick={() => playTap("select")} className="press flex min-h-44 flex-1 flex-col items-center justify-center rounded-3xl border-3 border-ink bg-teal p-4 shadow-hard">
        <Pic src={word("hello", g).img} className="h-[clamp(6rem,27dvh,21rem)] w-full" />
        <span className="text-4xl font-bold leading-[1.7]">نحكي</span>
      </Link>
      <nav aria-label="تمارين الكلام" className="grid grid-cols-2 gap-3">
        <Link href="/child/speech-practice" onClick={() => playTap("select")} className="press flex flex-col items-center justify-center gap-1 rounded-3xl border-3 border-ink bg-teal-soft p-3 shadow-hard-sm">
          <span className="grid size-16 place-items-center rounded-full border-3 border-ink bg-white">
            <Icon name="mic" size={36} />
          </span>
          <span className="text-lg font-bold">نتعلّم نحكي</span>
          <span>اضغط واحكي</span>
        </Link>
        <Link href="/child/live-coach" onClick={() => playTap("select")} className="press flex flex-col items-center justify-center gap-1 rounded-3xl border-3 border-ink bg-sun-soft p-3 shadow-hard-sm">
          <Pic src="/assets/mascots/fahm/hello.svg" className="h-16 w-full" />
          <span className="text-lg font-bold">نحكي مع فهم</span>
          <span>٣ دقايق</span>
        </Link>
      </nav>
      <nav className={cx("grid shrink-0 gap-3", cols)}>
        {doors.map((d) => (
          <Link key={d.href} href={d.href} onClick={() => playTap("select")} className="flex flex-col items-center gap-1">
            <span className={cx("press flex aspect-square w-full max-w-32 items-center justify-center rounded-3xl border-3 border-ink p-3 shadow-hard-sm", d.bg)}>
              <Pic src={word(d.pic, g).img} className="size-full" />
            </span>
            <span className={cx("text-center font-bold leading-[1.8]", doors.length === 4 ? "text-sm" : "text-base")}>{d.label}</span>
          </Link>
        ))}
      </nav>
    </main>
  );
}
