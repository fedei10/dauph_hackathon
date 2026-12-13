"use client";
import { AudioSettings } from "@/components/audio-settings";
import { Page } from "@/components/ui";

export default function Sounds() {
  return (
    <Page title="الأصوات" back="/parent/settings">
      <AudioSettings />
    </Page>
  );
}
