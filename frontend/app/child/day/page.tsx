"use client";
import { useEffect, useState } from "react";
import { ChildBar } from "@/components/child-bar";
import { Cheer } from "@/components/mascot";
import { Btn, cx, Pic } from "@/components/ui";
import { Icon } from "@/components/icon";
import { SAY } from "@/lib/copy";
import { say } from "@/lib/speech";
import { today, update, useApp } from "@/lib/store";
import { word, serverPicture } from "@/lib/words";

export default function Day() {
  const { child, routines: local, progress, stories } = useApp();
  const g = child!.gender;
  const routines = [
    ...local.map((r) => ({ ...r, icon: word(r.icon, g), steps: r.steps.map((id) => word(id, g)) })),
    ...stories.filter((s) => s.kind === "routine" && s.pages.length).map((s) => {
      const steps = s.pages.map((p, i) => ({ id: `${s.id}-${i}`, text: p.text, ...serverPicture(p, g) }));
      return { id: s.id, title: s.title, icon: steps[0], steps };
    }),
  ];
  const [day] = useState(today);
  const [open, setOpen] = useState(() => (routines.length > 1 && new Date().getHours() >= 15 ? routines[1].id : routines[0]?.id));
  const routine = routines.find((r) => r.id === open) ?? routines[0];
  const done = progress.day === day ? (progress.done[routine?.id] ?? 0) : 0;
  const steps = routine?.steps ?? [];
  const now = steps[done];
  const after = steps[done + 1];
  useEffect(() => {
    if (now) void say(now.text);
    // Only when the step changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [now?.id, routine?.id]);

  const setDone = (n: number) => {
    update((s) => ({ progress: { day, done: { ...(s.progress.day === day ? s.progress.done : {}), [routine.id]: n } } }));
    if (n >= steps.length) void say(SAY.done);
  };
  if (!routine) return null;
  return (
    <main className="mx-auto flex h-dvh max-w-2xl flex-col gap-4 px-5 pt-4 pb-6">
      <ChildBar>
        {routines.length > 1 && (
          <div className="flex min-w-0 gap-2 overflow-x-auto" role="tablist">
            {routines.map((r) => (
              <button
                key={r.id}
                type="button"
                role="tab"
                aria-selected={r.id === routine.id}
                onClick={() => setOpen(r.id)}
                className={cx("flex h-14 items-center gap-2 rounded-xl px-3 text-lg font-bold", r.id === routine.id && "bg-sun")}
              >
                <Pic pictogramId={r.icon.pictogramId} src={r.icon.img} size={36} />
                {r.title}
              </button>
            ))}
          </div>
        )}
      </ChildBar>
      {now ? (
        <>
          <div className="flex justify-center gap-3" role="status" aria-label={`${done + 1} / ${steps.length}`}>
            {steps.map((_, i) => (
              <span key={i} className={cx("flex size-7 items-center justify-center rounded-full border-3 border-ink", i < done ? "bg-teal" : i === done ? "bg-sun" : "bg-white")}>
                {i < done && <Icon name="check" size={16} />}
              </span>
            ))}
          </div>
          <button type="button" onClick={() => say(now.text)} className="flex min-h-0 flex-1 flex-col items-center rounded-3xl border-3 border-ink bg-white p-5">
            <Pic pictogramId={now.pictogramId} src={now.img} className="min-h-0 w-full flex-1" />
            <span className="text-3xl font-bold leading-[1.8]">{now.text}</span>
          </button>
          <Btn icon="check" className="h-20 text-2xl" onClick={() => setDone(done + 1)}>
            كمّلت
          </Btn>
          <div className="flex h-16 items-center justify-center gap-3 text-lg font-semibold text-soft">
            {after && (
              <>
                مبعد <Pic pictogramId={after.pictogramId} src={after.img} size={60} /> {after.text}
              </>
            )}
          </div>
        </>
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-5">
          <Cheer />
          <p className="text-3xl font-bold leading-normal">كمّلت {routine.title}!</p>
          <Btn tone="plain" icon="again" onClick={() => setDone(0)}>
            نعاودو
          </Btn>
        </div>
      )}
    </main>
  );
}
