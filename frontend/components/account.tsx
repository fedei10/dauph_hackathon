"use client";
import { SignIn, SignUp, useAuth } from "@clerk/nextjs";
import { useState, type ReactNode } from "react";
import { useApp } from "@/lib/store";
import { Btn, Note } from "./ui";

/** Shows its content only when the owner of this device is signed in. Otherwise asks to sign in. */
export function NeedsAccount({ why, children }: { why: string; children: ReactNode }) {
  const { isLoaded, isSignedIn, userId } = useAuth();
  const { ownerId } = useApp();
  const [mode, setMode] = useState<"up" | "in" | null>(null);
  if (!isLoaded) return <p className="text-lg text-soft">لحظة...</p>;
  if (isSignedIn && ownerId && ownerId !== userId) return <Note tone="coral">هذا موش الحساب اللي حضّر التطبيق. اخرج وادخل بالحساب الأول.</Note>;
  if (isSignedIn) return children;
  return (
    <>
      <p className="text-lg leading-relaxed">{why}</p>
      {mode === null ? (
        <>
          {!ownerId && <Btn onClick={() => setMode("up")}>اعمل حساب</Btn>}
          <Btn tone={ownerId ? "main" : "plain"} onClick={() => setMode("in")}>
            {ownerId ? "ادخل لحسابي" : "عندي حساب"}
          </Btn>
        </>
      ) : (
        <div className="flex justify-center">{mode === "up" ? <SignUp routing="hash" forceRedirectUrl="/parent/settings/account" /> : <SignIn routing="hash" forceRedirectUrl="/parent/settings/account" />}</div>
      )}
    </>
  );
}
