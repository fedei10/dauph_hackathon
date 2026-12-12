"use client";
import { useState } from "react";
import { cx, Page, Pic } from "@/components/ui";
import { Icon } from "@/components/icon";
import { update, useApp } from "@/lib/store";
import { pageWords, PAGES, word, type PageId } from "@/lib/words";

export default function Words() {
  const { child, hidden } = useApp();
  const [page, setPage] = useState<PageId>("core");
  return (
    <Page title="الكلمات الظاهرة" back="/parent/board">
      <p className="text-lg leading-relaxed text-soft">اضغط على كلمة باش تخبّيها. بلاصتها تقعد فارغة، باش الكلمات الأخرى ما يتحرّكوش.</p>
      <div className="-mx-5 flex gap-1 overflow-x-auto px-5" role="tablist">
        {PAGES.map((p) => (
          <button key={p.id} type="button" role="tab" aria-selected={p.id === page} onClick={() => setPage(p.id)} className={cx("h-12 shrink-0 rounded-xl px-4 font-semibold", p.id === page && "bg-sun")}>
            {p.label}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
        {pageWords(page, child!.grid).map((id) => {
          const w = word(id, child!.gender);
          const off = hidden.includes(id);
          return (
            <button
              key={id}
              type="button"
              role="switch"
              aria-checked={!off}
              aria-label={w.text}
              onClick={() => update({ hidden: off ? hidden.filter((x) => x !== id) : [...hidden, id] })}
              className={cx("relative flex flex-col items-center rounded-2xl border-3 p-2 font-semibold", off ? "border-dashed border-soft text-soft" : "border-ink bg-white")}
            >
              <Pic src={w.img} size={62} className={off ? "opacity-30" : ""} />
              {w.text}
              {off && (
                <span className="absolute top-1.5 right-1.5">
                  <Icon name="eyeoff" size={22} />
                </span>
              )}
            </button>
          );
        })}
      </div>
    </Page>
  );
}
