"use client";
import { useState } from "react";
import { ConditionQuestion, DifficultyQuestion } from "@/components/questions";
import { Btn, H2, Note, Page } from "@/components/ui";
import { emptyHealth, updateChild, useApp } from "@/lib/store";

export default function HealthSettings() {
  const child = useApp().child!;
  const girl = child.gender === "girl";
  const [sure, setSure] = useState(false);
  return (
    <Page title="الصحّة والصعوبات" back="/parent/settings">
      <Note>الأجوبة هاذي تقعد في التليفون هذا برك. ما نبعثوها لحتّى حد.</Note>
      <ConditionQuestion health={child.health} onChange={(health) => updateChild({ health })} girl={girl} />
      <H2>حاجات أخرى صعيبة</H2>
      <DifficultyQuestion health={child.health} onChange={(health) => updateChild({ health })} girl={girl} />
      <Btn tone="danger" icon="trash" onClick={() => (sure ? (updateChild({ health: emptyHealth }), setSure(false)) : setSure(true))}>
        {sure ? "متأكّد؟ اضغط مرّة أخرى" : "امسح الأجوبة هاذي"}
      </Btn>
    </Page>
  );
}
