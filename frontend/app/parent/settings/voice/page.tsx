"use client";
import { useAuth } from "@clerk/nextjs";
import { useEffect } from "react";
import { VoiceQuestion } from "@/components/questions";
import { AudioSettings } from "@/components/audio-settings";
import { Page } from "@/components/ui";
import { updateChild, useApp } from "@/lib/store";
import { pushProfile } from "@/lib/sync";

export default function Voice() {
  const child = useApp().child!;
  const { getToken } = useAuth();
  useEffect(() => () => void pushProfile(getToken), [getToken]);
  return (
    <Page title="الصوت" back="/parent/settings">
      <VoiceQuestion value={child.voice} onChange={(voice) => updateChild({ voice })} />
      <AudioSettings />
    </Page>
  );
}
