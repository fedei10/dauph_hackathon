"use client";
import { useState } from "react";
import { PicturePicker } from "@/components/picture-picker";
import { Btn, Field, H2, IconBtn, MiniPic, Page } from "@/components/ui";
import { say } from "@/lib/speech";
import { uid, update, useApp } from "@/lib/store";
import { customWord, word } from "@/lib/words";

export default function Mine() {
  const { child, custom } = useApp();
  const g = child!.gender;
  const [text, setText] = useState("");
  const [pic, setPic] = useState<string>();
  const clean = text.trim();
  return (
    <Page title="كلمات من عندي" back="/parent/board">
      {custom.length > 0 && (
        <ul className="divide-y-2 divide-ink/15">
          {custom.map((c) => {
            const w = customWord(c, g);
            return (
              <li key={c.id} className="flex items-center gap-2 py-2">
                <MiniPic src={w.img} cls={w.cls} />
                <span className="flex-1 ps-1 text-lg font-semibold">{w.text}</span>
                <IconBtn icon="sound" label={`اسمع ${w.text}`} onClick={() => say(w.text)} />
                <IconBtn icon="trash" label={`امسح ${w.text}`} onClick={() => update({ custom: custom.filter((x) => x.id !== c.id) })} />
              </li>
            );
          })}
        </ul>
      )}
      <section className="flex flex-col gap-4">
        <H2>زيد كلمة</H2>
        <Field label="الكلمة" value={text} maxLength={30} onChange={(e) => setText(e.target.value)} placeholder="مثلا: لولو، طاطا سناء" />
        <PicturePicker value={pic} onPick={setPic} gender={g} />
        <div className="flex gap-3">
          <Btn tone="plain" icon="sound" disabled={!clean} onClick={() => say(clean)}>
            اسمع
          </Btn>
          <Btn
            className="flex-1"
            disabled={!clean || !pic}
            onClick={() => {
              update({ custom: [...custom, { id: `own-${uid()}`, text: clean, pic: pic!, cls: word(pic!).cls }] });
              setText("");
              setPic(undefined);
            }}
          >
            زيدها للّوحة
          </Btn>
        </div>
      </section>
    </Page>
  );
}
