"use client";
import { useClerk, useUser } from "@clerk/nextjs";
import { NeedsAccount } from "@/components/account";
import { Btn, Note, Page } from "@/components/ui";
import { useApp } from "@/lib/store";

export default function Account() {
  const { user } = useUser();
  const { signOut } = useClerk();
  const { remote } = useApp();
  return (
    <Page title="الحساب" back="/parent/settings">
      <NeedsAccount why="الحساب يحفظ اسم صغيرك واستعمال اللوحة، ويحضّرلكم حكايات جديدة.">
        <p className="text-lg leading-relaxed">
          داخل بـ <bdi className="font-semibold">{user?.primaryEmailAddress?.emailAddress}</bdi>
        </p>
        <Note tone={remote ? "sky" : "sun"}>{remote ? "اللوحة مربوطة بالحساب." : "مازلنا ما ربطناش اللوحة بالحساب. نعاودو وحدنا كي يجي الأنترنات."}</Note>
      </NeedsAccount>
      {user && (
        <Btn tone="plain" onClick={() => signOut({ redirectUrl: "/parent/settings" })}>
          اخرج من الحساب
        </Btn>
      )}
    </Page>
  );
}
