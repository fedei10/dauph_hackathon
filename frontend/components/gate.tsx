"use client";
import { SignIn, useAuth, useClerk } from "@clerk/nextjs";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { clearFiles } from "@/lib/files";
import { checkPin, clearTries, failed, tries, touchAdult, unlock, useAdultOpen } from "@/lib/pin";
import { eraseAll, update, useApp } from "@/lib/store";
import { Icon } from "./icon";
import { NewPin, PinPad } from "./pin-pad";
import { Btn, cx, IconBtn, IconLink, Note } from "./ui";

const TABS = [
  { href: "/parent", label: "اليوم", icon: "home" },
  { href: "/parent/goals", label: "الأهداف", icon: "flag" },
  { href: "/parent/board", label: "اللوحة", icon: "grid" },
  { href: "/parent/settings", label: "الإعدادات", icon: "tune" },
] as const;

/** Everything under it needs the PIN. */
export function Gate({ children }: { children: ReactNode }) {
  const open = useAdultOpen();
  const { pinResetFrom } = useApp();
  const path = usePathname();
  const [forgot, setForgot] = useState(false);
  if (pinResetFrom) return <Reset />;
  if (!open) return forgot ? <Forgot onBack={() => setForgot(false)} /> : <Ask onForgot={() => setForgot(true)} />;
  return (
    <div onPointerDownCapture={touchAdult} onKeyDownCapture={touchAdult} className="pb-20">
      {children}
      <nav className="fixed inset-x-0 bottom-0 z-30 border-t-3 border-ink bg-white pb-[env(safe-area-inset-bottom)]">
        <div className="mx-auto flex h-18 max-w-xl items-stretch">
          {TABS.map((t) => {
            const on = t.href === "/parent" ? path === t.href || path === "/parent/report" : path.startsWith(t.href);
            return (
              <Link key={t.href} href={t.href} aria-current={on ? "page" : undefined} className="flex flex-1 flex-col items-center justify-center gap-0.5 text-sm font-semibold">
                <span className={cx("flex h-8 w-14 items-center justify-center rounded-full", on && "bg-sun")}>
                  <Icon name={t.icon} />
                </span>
                {t.label}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}

function Ask({ onForgot }: { onForgot: () => void }) {
  const { pin } = useApp();
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [wait, setWait] = useState(0);
  const [until, setUntil] = useState(() => tries().until);
  useEffect(() => {
    const tick = () => setWait(Math.max(0, Math.ceil((until - Date.now()) / 1000)));
    tick();
    const t = setInterval(tick, 500);
    return () => clearInterval(t);
  }, [until]);
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col px-5 pt-4 pb-6">
      <IconLink href="/child" icon="back" label="ارجع للوحة" className="-ms-3" />
      <div className="flex flex-1 flex-col justify-center gap-6">
        <h1 className="text-center text-2xl font-bold">اكتب الكود متاعك</h1>
        <PinPad
          value={value}
          disabled={wait > 0}
          error={wait > 0 ? `استنّى ${wait} ثانية` : error}
          onChange={(v) => {
            setValue(v);
            if (v) setError("");
          }}
          onFull={async (v) => {
            if (pin && (await checkPin(v, pin))) {
              clearTries();
              unlock();
            } else {
              setUntil(failed().until);
              setError("موش هذا الكود. عاود.");
              setValue("");
            }
          }}
        />
      </div>
      <button type="button" onClick={onForgot} className="min-h-12 text-lg font-semibold underline underline-offset-8">
        نسيت الكود
      </button>
    </main>
  );
}

function Forgot({ onBack }: { onBack: () => void }) {
  const { ownerId } = useApp();
  const { signOut } = useClerk();
  const { sessionId } = useAuth();
  const router = useRouter();
  const [sure, setSure] = useState(false);
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-5 px-5 pt-4 pb-8">
      <IconBtn icon="back" label="ارجع" onClick={onBack} className="-ms-3" />
      <h1 className="text-2xl font-bold">نسيت الكود؟</h1>
      {ownerId ? (
        <>
          <p className="text-lg leading-relaxed">عاود ادخل لحسابك، ومبعد اختار كود جديد. ما يضيع شي.</p>
          <Btn
            onClick={async () => {
              update({ pinResetFrom: sessionId ?? "none" });
              await signOut({ redirectUrl: "/parent" });
            }}
          >
            ادخل لحسابي
          </Btn>
        </>
      ) : (
        <>
          <p className="text-lg leading-relaxed">ما عندكش حساب، ما نجّموش نعرفو إنت شكون. الحلّ الوحيد: تمسح كل شي وتبدا من جديد.</p>
          <Note tone="coral">يتمسحو الأجوبة، الكلمات اللي زدتهم، التصاور والتقارير. ما يرجعوش.</Note>
          <Btn
            tone="danger"
            icon="trash"
            onClick={async () => {
              if (!sure) return setSure(true);
              await clearFiles().catch(() => undefined);
              clearTries();
              eraseAll();
              router.replace("/");
            }}
          >
            {sure ? "متأكّد؟ اضغط مرّة أخرى" : "امسح كل شي"}
          </Btn>
        </>
      )}
    </main>
  );
}

function Reset() {
  const { ownerId, pinResetFrom } = useApp();
  const { isLoaded, isSignedIn, userId, sessionId } = useAuth();
  const fresh = isSignedIn && sessionId !== pinResetFrom;
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-5 px-5 pt-4 pb-8">
      <IconBtn icon="back" label="ارجع" onClick={() => update({ pinResetFrom: null })} className="-ms-3" />
      <h1 className="text-2xl font-bold">كود جديد</h1>
      {!isLoaded ? (
        <p className="text-lg">لحظة...</p>
      ) : !fresh ? (
        <div className="flex justify-center">
          <SignIn routing="hash" forceRedirectUrl="/parent" />
        </div>
      ) : userId !== ownerId ? (
        <Note tone="coral">هذا موش الحساب اللي حضّر التطبيق. ادخل بالحساب الأول.</Note>
      ) : (
        <NewPin
          onDone={(pin) => {
            clearTries();
            update({ pin, pinResetFrom: null });
            unlock();
          }}
        />
      )}
    </main>
  );
}
