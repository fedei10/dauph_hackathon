"use client";
import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { AgeQuestion, GenderQuestion, LovesQuestion, One } from "@/components/questions";
import { Field, H2, Page } from "@/components/ui";
import { SPEECH } from "@/lib/health";
import { updateChild, useApp } from "@/lib/store";
import { pushProfile } from "@/lib/sync";

export default function ChildSettings() {
  const child = useApp().child!;
  const { getToken } = useAuth();
  const [year] = useState(() => new Date().getFullYear());
  const [name, setName] = useState(child.name);
  // What changed is sent once, when the parent leaves the screen.
  useEffect(() => () => void pushProfile(getToken), [getToken]);
  const girl = child.gender === "girl";
  return (
    <Page title={child.name} back="/parent/settings">
      <Field label="الاسم" value={name} maxLength={40} onChange={(e) => { setName(e.target.value); if (e.target.value.trim()) updateChild({ name: e.target.value.trim() }); }} />
      <GenderQuestion value={child.gender} onChange={(gender) => updateChild({ gender })} />
      <H2>العمر</H2>
      <AgeQuestion year={year} birthYear={child.birthYear} onChange={(birthYear) => updateChild({ birthYear })} />
      <H2>{girl ? "كيفاش تتكلّم توّا؟" : "كيفاش يتكلّم توّا؟"}</H2>
      <One options={SPEECH} value={child.speech} onChange={(speech) => updateChild({ speech })} girl={girl} />
      <H2>{girl ? "شنوة تحبّ؟" : "شنوة يحبّ؟"}</H2>
      <LovesQuestion value={child.loves} onChange={(loves) => updateChild({ loves })} gender={child.gender} />
    </Page>
  );
}
