"use client";
import { Btn } from "@/components/ui";
export default function ErrorScreen() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col justify-center gap-5 px-6">
      <h1 className="text-2xl font-bold">فمّا مشكلة صغيرة</h1>
      <p className="text-lg leading-relaxed text-soft">ما ضاع شي. عاود حلّ التطبيق.</p>
      <Btn onClick={() => window.location.reload()}>عاود</Btn>
    </main>
  );
}
