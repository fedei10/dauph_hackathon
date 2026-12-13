"use client";
import { useState } from "react";
import { PicGrid } from "@/components/questions";
import { H2, Note, Page, Toggle } from "@/components/ui";
import { allowCamera, atHome, showKinds } from "@/lib/show";
import { update, useApp } from "@/lib/store";

export default function Camera() {
  const { show, child } = useApp();
  const [refused, setRefused] = useState(false);
  const girl = child!.gender === "girl";
  async function turn(on: boolean) {
    const ok = !on || (await allowCamera());
    setRefused(!ok);
    // Turning it on tries the larger model again: see Services.
    if (ok) update({ show: { on, words: show.words } });
  }
  // At least one object stays, or there is no game.
  const pick = (words: string[]) => atHome({ ...show, words }).length && update({ show: { ...show, words } });
  return (
    <Page title="لعبة الكاميرا" back="/parent/settings">
      <Toggle on={show.on} onChange={turn} label="الكاميرا في اللعب" sub={girl ? "تورّي حاجة للتليفون، والتليفون يعرفها." : "يورّي حاجة للتليفون، والتليفون يعرفها."} />
      {refused && <Note tone="coral">التليفون ما خلّاش الكاميرا تخدم. حلّها من إعدادات المتصفّح.</Note>}
      <Note>التصاور ما يتسجّلوش وما يخرجوش من التليفون.</Note>
      {show.on && (
        <>
          {show.wide === undefined && <Note tone="sun">نزيدو في كلمات أخرى… 80 ميغا، مرّة برك. خير بالويفي.</Note>}
          <H2>شنوّة عندكم في الدار؟</H2>
          {showKinds(show.wide).map(({ label, ids }) => (
            <section key={label} className="flex flex-col gap-3">
              <h3 className="font-semibold leading-relaxed text-soft">{label}</h3>
              <PicGrid ids={ids} value={show.words} onChange={pick} gender={child!.gender} />
            </section>
          ))}
        </>
      )}
    </Page>
  );
}
