"use client";

import { useAuth } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useLayoutEffect, useState } from "react";
import { handOffCoach } from "@/lib/coach-handoff";
import { lock, useAdultOpen } from "@/lib/pin";
import { useApp } from "@/lib/store";
import { Card, Choice, H2, Pic } from "./ui";

export function CoachConsent() {
  const { userId, sessionId } = useAuth();
  const { ownerId, remote } = useApp();
  const open = useAdultOpen();
  if (!open || !remote || !sessionId || userId !== ownerId) return null;
  return <CoachHandoff key={remote.childId + sessionId} childId={remote.childId} sessionId={sessionId} />;
}

/** Shown only after a parent has created or verified the PIN. During first
 * setup the child can still be syncing when the parent reads the notice. */
export function CoachHandoff({ childId, sessionId }: { childId?: string; sessionId: string }) {
  const router = useRouter();
  const [agreed, setAgreed] = useState(false);
  const [progress, setProgress] = useState(0);

  useLayoutEffect(() => () => {
    setAgreed(false);
    setProgress(0);
  }, []);

  function slide(value: number) {
    if (!agreed || !childId) return;
    setProgress(value);
    if (value < 100) return;
    handOffCoach(childId, sessionId);
    lock();
    router.replace("/child/live-coach");
  }

  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <Pic src="/assets/mascots/fahm/hello.svg" size={66} />
        <div>
          <H2>الحوار المباشر مع فهم</H2>
          <p className="text-soft">٣ كلمات · ٣ دقايق · حصّة وحدة</p>
        </div>
      </div>
      <p className="leading-relaxed">
        كي الصغير يضغط «نبدأو بالميكرو»، فهم يقول الكلمة وبعد يسمع الجواب وحدو، حتّى لـ٥ ثواني في كلّ محاولة. تنجّم تسكّر الميكرو في أيّ وقت.
      </p>
      <p className="text-sm leading-relaxed text-soft">
        الصوت يمشي للسيرفر وAzure باش نعرفو الكلمة. ما نخزّنوش التسجيل. كان موش متأكّدين، نبعثو النصّ للذكاء الاصطناعي. النتيجة والكلمة اللي سمعناها يتسجّلوا باش تراجعهم.
      </p>
      <Choice multi on={agreed} onClick={() => { setAgreed(!agreed); setProgress(0); }}>
        نوافق على الميكرو التلقائي للحصّة هاذي
      </Choice>
      {!childId && (
        <p role="status" className="text-sm leading-relaxed text-soft">
          نستناو اللوحة تتربط بالحساب. تنجّم تكمّل توّا وتفعّل الميكرو من «نتعلّم نحكي» في فضاء الوالدين.
        </p>
      )}
      <label className="flex flex-col gap-2 rounded-2xl bg-teal-soft p-3 text-center font-bold">
        عدّي التليفون للصغير
        <input type="range" dir="rtl" min={0} max={100} value={progress} disabled={!agreed || !childId}
          onChange={e => slide(e.currentTarget.valueAsNumber)}
          onPointerUp={() => setProgress(0)} onPointerCancel={() => setProgress(0)}
          className="h-11 w-full cursor-pointer accent-ink disabled:cursor-default disabled:opacity-40 [&::-webkit-slider-thumb]:scale-200 [&::-moz-range-thumb]:scale-200" />
        <span aria-hidden className="text-sm font-normal">جرّ للّيسار للآخر باش تسكّر فضاء الولي وتفتح التمرين</span>
      </label>
    </Card>
  );
}
