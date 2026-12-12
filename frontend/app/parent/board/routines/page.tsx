"use client";
import { useState } from "react";
import { cx, H2, IconBtn, MiniPic, Page, Pic } from "@/components/ui";
import { update, useApp } from "@/lib/store";
import { ROUTINE_STEPS, word } from "@/lib/words";

export default function Routines() {
  const { child, routines } = useApp();
  const g = child!.gender;
  const [open, setOpen] = useState(routines[0].id);
  const r = routines.find((x) => x.id === open)!;
  const save = (steps: string[]) => update({ routines: routines.map((x) => (x.id === r.id ? { ...x, steps } : x)) });
  const move = (i: number, by: number) => {
    const s = [...r.steps];
    [s[i], s[i + by]] = [s[i + by], s[i]];
    save(s);
  };
  return (
    <Page title="النهار خطوة بخطوة" back="/parent/board">
      <div className="flex gap-2" role="tablist">
        {routines.map((x) => (
          <button key={x.id} type="button" role="tab" aria-selected={x.id === open} onClick={() => setOpen(x.id)} className={cx("h-12 rounded-xl px-5 text-lg font-semibold", x.id === open && "bg-sun")}>
            {x.title}
          </button>
        ))}
      </div>
      <ol className="divide-y-2 divide-ink/15">
        {r.steps.map((id, i) => {
          const w = word(id, g);
          return (
            <li key={id} className="flex items-center py-1.5">
              <MiniPic src={w.img} />
              <span className="flex-1 ps-3 text-lg font-semibold">{w.text}</span>
              <IconBtn icon="up" label={`طلّع ${w.text}`} disabled={i === 0} onClick={() => move(i, -1)} className="disabled:opacity-25" />
              <IconBtn icon="down" label={`هبّط ${w.text}`} disabled={i === r.steps.length - 1} onClick={() => move(i, 1)} className="disabled:opacity-25" />
              <IconBtn icon="x" label={`نحّي ${w.text}`} disabled={r.steps.length === 1} onClick={() => save(r.steps.filter((x) => x !== id))} className="disabled:opacity-25" />
            </li>
          );
        })}
      </ol>
      <H2>زيد خطوة</H2>
      <div className="grid grid-cols-4 gap-2">
        {ROUTINE_STEPS.filter((x) => !r.steps.includes(x)).map((id) => {
          const w = word(id, g);
          return (
            <button key={id} type="button" onClick={() => save([...r.steps, id])} className="flex flex-col items-center rounded-xl bg-white p-1.5 text-[13px] font-semibold">
              <Pic src={w.img} size={52} />
              {w.text}
            </button>
          );
        })}
      </div>
    </Page>
  );
}
