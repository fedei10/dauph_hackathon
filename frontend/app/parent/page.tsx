"use client";
import { useState } from "react";
import { Card, H2, IconLink, LinkBtn, MiniPic, Row } from "@/components/ui";
import { Icon } from "@/components/icon";
import { count, report } from "@/lib/report";
import { useApp } from "@/lib/store";

const IDEAS = [
  "اختار كلمة وحدة اليوم، كيما «زيد»، وقولها وإنت تمسّ التصويرة.",
  "قبل ما تعاون، استنّى وعدّ حتّى لخمسة.",
  "خلّي التليفون قدّامو وقت الماكلة، موش كان وقت القراية.",
  "كي يمسّ كلمة، عاود قولها بصوتك.",
  "ما تصلّحوش. زيد كلمة برك: «ماء» ترجع «نحب ماء».",
  "خلّيه يقول «لا». حتّى «لا» كلام.",
  "مسّ إنت التصاور زادة. هو يتعلّم كي يشوفك.",
];
const GIRL: [string, string][] = [["قدّامو", "قدّامها"], ["يمسّ", "تمسّ"], ["تصلّحوش", "تصلّحهاش"], ["خلّيه يقول", "خلّيها تقول"], ["هو يتعلّم كي يشوفك", "هي تتعلّم كي تشوفك"]];

export default function Today() {
  const app = useApp();
  const { name, gender } = app.child!;
  const girl = gender === "girl";
  const [r] = useState(() => report(app, 1));
  const [idea] = useState(() => IDEAS[new Date().getDay()]);
  const tip = girl ? GIRL.reduce((t, [a, b]) => t.replace(a, b), idea) : idea;
  return (
    <main className="mx-auto flex min-h-[calc(100dvh-5rem)] max-w-xl flex-col gap-5 px-5 pt-5 pb-8">
      <header className="flex items-center">
        <h1 className="flex-1 text-2xl font-bold">نهار {name}</h1>
        <IconLink href="/child" icon="lock" label="سكّر فضاء الوالدين" className="-me-3" />
      </header>
      {r.taps ? (
        <section>
          <p className="text-xl font-semibold leading-relaxed">
            {girl ? "قالت" : "قال"} {count(r.taps, "كلمة وحدة", "زوز كلمات", "كلمات")}
            {r.sentences > 0 && <> و{count(r.sentences, "جملة وحدة", "زوز جمل", "جمل")}</>} اليوم.
          </p>
          <ul className="mt-4 flex flex-wrap gap-3">
            {r.top.map(({ word, n }) => (
              <li key={word.id} className="flex items-center gap-2 pe-2">
                <MiniPic src={word.img} pictogramId={word.pictogramId} cls={word.cls} />
                <span className="font-semibold">{word.text}</span>
                {n > 1 && <span className="text-soft">×{n}</span>}
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <p className="text-lg leading-relaxed text-soft">مازالت اللوحة ما تحلّتش اليوم. حلّوها مع بعضكم 5 دقايق.</p>
      )}
      <Card tone="bg-sun-soft">
        <H2>فكرة اليوم</H2>
        <p className="mt-1 text-lg leading-relaxed">{tip}</p>
      </Card>
      <div className="border-y-2 border-ink/15">
        <Row href="/parent/report" title="تقرير الجمعة" lead={<Icon name="bars" />} />
        <Row href="/parent/speech" title="نتعلّم نحكي" sub="الحوار المباشر مع فهم ومتابعة النطق" lead={<Icon name="mic" />} />
      </div>
      <div className="flex-1" />
      <LinkBtn href="/child">ارجع للوحة {name}</LinkBtn>
    </main>
  );
}
