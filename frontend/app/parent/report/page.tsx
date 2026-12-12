"use client";
import { useState } from "react";
import { Btn, cx, H2, MiniPic, Note, Page } from "@/components/ui";
import { count, report } from "@/lib/report";
import { useApp } from "@/lib/store";

export default function Report() {
  const app = useApp();
  const child = app.child!;
  const [r] = useState(() => report(app, 7));
  const [sent, setSent] = useState("");
  const max = Math.max(1, ...r.days.map((d) => d.n));
  const said = child.gender === "girl" ? "قالت" : "قال";
  const summary = `${said} ${child.name} ${count(r.taps, "كلمة وحدة", "زوز كلمات", "كلمات")} في 7 أيّام، منهم ${count(r.different, "كلمة مختلفة", "زوز مختلفين", "مختلفين")}.`;

  async function share() {
    const text = [summary, r.longest && `أطول جملة: ${r.longest}`, r.top.length && `أكثر كلمات: ${r.top.map((t) => `${t.word.text} (${t.n})`).join("، ")}`].filter(Boolean).join("\n");
    try {
      if (navigator.share) await navigator.share({ title: `تقرير ${child.name}`, text });
      else {
        await navigator.clipboard.writeText(text);
        setSent("التقرير تنسخ. الصقو وين تحب.");
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") setSent("ما نجمناش نبعثو. عاود جرّب.");
    }
  }
  return (
    <Page title="تقرير الجمعة" back="/parent">
      {r.taps === 0 ? (
        <p className="text-lg leading-relaxed text-soft">مازال ما فمّا شي. التقرير يتعمّر وحدو كي تستعملو اللوحة.</p>
      ) : (
        <>
          <p className="text-xl font-semibold leading-relaxed">{summary}</p>
          <figure>
            <figcaption className="mb-3 text-soft">قدّاش من كلمة كل نهار</figcaption>
            <ol className="flex h-44 items-stretch gap-2">
              {r.days.map((d, i) => (
                <li key={i} className="flex min-w-0 flex-1 flex-col items-center justify-end">
                  <span className="text-sm font-semibold">{d.n || ""}</span>
                  <span className={cx("w-full rounded-t-lg", d.n ? "bg-teal" : "bg-ink/15")} style={{ height: `${d.n ? Math.max(6, (d.n / max) * 70) : 1.5}%` }} />
                  <span className="mt-1 text-[11px] text-soft">{d.label}</span>
                </li>
              ))}
            </ol>
          </figure>
          {r.longest && (
            <section>
              <H2>أطول جملة</H2>
              <p className="text-xl leading-relaxed">{r.longest}</p>
            </section>
          )}
          <section>
            <H2>أكثر كلمات مستعملة</H2>
            <ul className="mt-2 flex flex-col gap-3">
              {r.top.map(({ word, n }) => (
                <li key={word.id} className="flex items-center gap-3 text-lg">
                  <MiniPic src={word.img} pictogramId={word.pictogramId} cls={word.cls} />
                  <span className="flex-1 font-semibold">{word.text}</span>
                  <span className="text-soft">{count(n, "مرّة", "مرّتين", "مرّات")}</span>
                </li>
              ))}
            </ul>
          </section>
          {sent && <Note>{sent}</Note>}
          <Btn onClick={share}>ابعث التقرير</Btn>
        </>
      )}
    </Page>
  );
}
