"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Peek } from "@/components/mascot";
import { Btn } from "@/components/ui";
import { emptyHealth, update, useAppOrNull } from "@/lib/store";

export default function Welcome() {
  const app = useAppOrNull();
  const router = useRouter();
  const ready = !!app?.child;
  useEffect(() => {
    if (ready) router.replace("/child");
  }, [ready, router]);
  if (!app || ready) return <div className="min-h-dvh" />;
  const started = (app.draft?.step ?? 0) > 0;
  return (
    <main className="relative mx-auto flex h-dvh max-w-xl flex-col justify-between px-6 pt-16 pb-8">
      <div className="relative z-10">
        <p className="text-7xl font-bold leading-[1.6]">فهم</p>
        <h1 className="mt-2 max-w-72 text-2xl font-bold leading-relaxed">صوت لكلّ صغير، بالدارجة متاعنا</h1>
        <p className="mt-3 max-w-72 text-lg leading-relaxed text-soft">يمسّ التصويرة، والتليفون يحكي في بلاصتو.</p>
      </div>
      <Peek side="end" size={330} className="bottom-40" />
      <div className="relative z-10 flex flex-col gap-3">
        <Btn
          onClick={() => {
            if (!app.draft) update({ draft: { health: emptyHealth, step: 0 } });
            router.push("/setup");
          }}
        >
          {started ? "كمّل من وين وقفت" : "نبداو"}
        </Btn>
        <p className="text-center text-[15px] text-soft">للوالدين. 5 دقايق برك.</p>
      </div>
    </main>
  );
}
