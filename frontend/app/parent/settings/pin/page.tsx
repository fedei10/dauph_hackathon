"use client";
import { useRouter } from "next/navigation";
import { NewPin } from "@/components/pin-pad";
import { Page } from "@/components/ui";
import { update } from "@/lib/store";

export default function PinSettings() {
  const router = useRouter();
  return (
    <Page title="كود جديد" back="/parent/settings">
      <NewPin
        onDone={(pin) => {
          update({ pin });
          router.push("/parent/settings");
        }}
      />
    </Page>
  );
}
