"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Btn, Card, H2, Note, Page } from "@/components/ui";
import { clearFiles } from "@/lib/files";
import { eraseAll, useApp } from "@/lib/store";

export default function Privacy() {
  const { remote } = useApp();
  const router = useRouter();
  const [sure, setSure] = useState(false);
  return (
    <Page title="المعلومات متاعكم" back="/parent/settings">
      <Card>
        <H2>يقعدو في التليفون هذا</H2>
        <p className="mt-1 text-lg leading-relaxed">أجوبة الصحّة، الحساسية، التصاور، والكود. الكاميرا في اللعب ما تسجّل حتّى شي.</p>
      </Card>
      <Card>
        <H2>يمشيو للسيرفر كان عندك حساب</H2>
        <p className="mt-1 text-lg leading-relaxed">الاسم، عام الولادة، مستوى الكلام، الصوت وعدد التصاور، الكلمات اللي تمسّو، والأهداف اللي تكتبهم.</p>
      </Card>
      <H2>امسح كل شي من التليفون</H2>
      {remote && <Note tone="sun">اللي في السيرفر ما يتمسحش من هنا توّا.</Note>}
      <Btn
        tone="danger"
        icon="trash"
        onClick={async () => {
          if (!sure) return setSure(true);
          await clearFiles().catch(() => undefined);
          eraseAll();
          router.replace("/");
        }}
      >
        {sure ? "متأكّد؟ ما يرجعوش" : "امسح كل شي"}
      </Btn>
    </Page>
  );
}
