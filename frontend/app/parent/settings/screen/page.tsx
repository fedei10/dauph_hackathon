"use client";
import { GridQuestion, One } from "@/components/questions";
import { H2, Note, Page, Toggle } from "@/components/ui";
import { advise, TOUCH } from "@/lib/health";
import { updateChild, useApp } from "@/lib/store";

export default function Screen() {
  const child = useApp().child!;
  const advice = advise({ touch: child.touch, speech: child.speech, birthYear: child.birthYear, difficulties: child.health.difficulties }, new Date().getFullYear());
  const girl = child.gender === "girl";
  return (
    <Page title="الشاشة واللعب" back="/parent/settings">
      <H2>قدّاش من تصويرة؟</H2>
      <GridQuestion value={child.grid} advised={advice.grid} onChange={(grid) => updateChild({ grid })} />
      <Note tone="sun">كي تبدّل العدد، البلايص يتبدّلو. ما تبدّلوش بالبرشا.</Note>
      <H2>{girl ? "كيفاش تمسّ الشاشة؟" : "كيفاش يمسّ الشاشة؟"}</H2>
      <One options={TOUCH} value={child.touch} onChange={(touch) => updateChild({ touch })} girl={girl} />
      <Toggle on={child.motion} onChange={(motion) => updateChild({ motion })} label="الحركة في الشاشة" />
      <H2>قدّاش من اختيار في اللعب؟</H2>
      <One options={[{ id: "2", label: "زوز" }, { id: "3", label: "ثلاثة" }, { id: "4", label: "أربعة" }]} value={String(child.games)} onChange={(n) => updateChild({ games: Number(n) as 2 | 3 | 4 })} girl={girl} />
    </Page>
  );
}
