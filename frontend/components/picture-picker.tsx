"use client";
import { useState } from "react";
import { allWordIds, word, type Gender } from "@/lib/words";
import { cx, Pic } from "./ui";

/** Finds one of the drawings by its word. */
export function PicturePicker({ value, onPick, gender }: { value?: string; onPick: (id: string) => void; gender: Gender }) {
  const [q, setQ] = useState("");
  const ids = allWordIds.filter((id) => word(id, gender).text.includes(q.trim()));
  return (
    <div className="flex flex-col gap-3">
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="لوّج على تصويرة" aria-label="لوّج على تصويرة" className="h-14 w-full rounded-2xl border-3 border-ink bg-white px-4 text-lg placeholder:text-soft" />
      <div className="grid max-h-80 grid-cols-4 gap-2 overflow-y-auto">
        {ids.map((id) => {
          const w = word(id, gender);
          return (
            <button key={id} type="button" aria-pressed={value === id} onClick={() => onPick(id)} className={cx("flex flex-col items-center rounded-xl p-1.5 text-[13px] font-semibold", value === id ? "bg-sun" : "bg-white")}>
              <Pic src={w.img} size={52} />
              <span className="w-full truncate text-center leading-relaxed">{w.text}</span>
            </button>
          );
        })}
      </div>
      {!ids.length && <p className="text-soft">ما لقيناش. جرّب كلمة أخرى.</p>}
    </div>
  );
}
