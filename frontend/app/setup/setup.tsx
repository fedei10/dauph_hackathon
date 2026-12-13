"use client";
import { SignIn, SignUp, useAuth } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useState, type ReactNode } from "react";
import { useClerkMode } from "@/components/account";
import { CoachHandoff } from "@/components/coach-consent";
import { Cheer, Peek } from "@/components/mascot";
import { NewPin } from "@/components/pin-pad";
import { AgeQuestion, ConditionQuestion, DifficultyQuestion, GenderQuestion, GridQuestion, LovesQuestion, One } from "@/components/questions";
import { Btn, Card, Field, IconBtn, Note, Toggle } from "@/components/ui";
import { api, type ChildRead, type Page } from "@/lib/api";
import { advise, GUARDIANS, SPEECH, TOUCH } from "@/lib/health";
import { emptyHealth, getApp, update, useAppOrNull, type AppState, type Child, type Draft } from "@/lib/store";

const STEPS = ["account", "child", "age", "condition", "difficulties", "speech", "touch", "board", "loves", "pin", "done"] as const;

export function Setup() {
  const app = useAppOrNull();
  return app ? <Questions app={app} /> : <div className="min-h-dvh" />;
}

function Questions({ app }: { app: AppState }) {
  const router = useRouter();
  const auth = useAuth();
  const [year] = useState(() => new Date().getFullYear());
  const [finished, setFinished] = useState<string | null>(null);

  // Only the parent who just confirmed this PIN can authorize a first
  // session here. Never restore this step from a draft or cached navigation.
  const [firstSession, setFirstSession] = useState<{ id: string; pin: NonNullable<Draft["pin"]> }>();
  useLayoutEffect(() => () => setFirstSession(undefined), []);
  useEffect(() => {
    if (!firstSession) return;
    const timer = window.setTimeout(() => setFirstSession(undefined), 10 * 60_000);
    return () => window.clearTimeout(timer);
  }, [firstSession]);

  const busy = app.child && !finished;
  useEffect(() => {
    if (app.child && !finished) router.replace("/child");
  }, [app, finished, router]);
  if (busy) return <div className="min-h-dvh" />;

  const d: Draft = app.draft ?? { health: emptyHealth, step: 0 };
  const set = (change: Partial<Draft>) => update((s) => ({ draft: { ...(s.draft ?? { health: emptyHealth, step: 0 }), ...change } }));
  const step = finished ? "done" : STEPS[Math.min(d.step, STEPS.length - 2)];
  const index = STEPS.indexOf(step);
  const girl = d.gender === "girl";
  const name = d.name?.trim() || "";
  const advice = advise({ touch: d.touch, speech: d.speech, birthYear: d.birthYear, difficulties: d.health.difficulties }, year);
  const go = (by: number) => {
    window.scrollTo(0, 0);
    if (d.step + by < 0) router.push("/");
    else set({ step: d.step + by });
  };

  function finish(pin: NonNullable<Draft["pin"]>) {
    const child: Child = {
      name,
      gender: d.gender ?? "boy",
      birthYear: d.birthYear ?? year - 6,
      guardian: d.guardian ?? "other",
      speech: d.speech ?? "emerging",
      touch: d.touch ?? "easy",
      health: d.health,
      loves: d.loves ?? [],
      grid: d.grid ?? advice.grid,
      motion: d.motion ?? advice.motion,
      games: 2,
    };
    window.scrollTo(0, 0);
    if (auth.isSignedIn && auth.sessionId && (!app.ownerId || app.ownerId === auth.userId)) {
      setFirstSession({ id: auth.sessionId, pin });
    }
    setFinished(name);
    update({ child, pin, draft: null });
  }

  const screens: Record<(typeof STEPS)[number], { title: string; text?: string; body: ReactNode; can?: boolean; skip?: boolean; peek?: "start" | "end"; own?: boolean }> = {
    account: {
      title: "حسابك",
      text: "باش تلقى كل شي كان تبدّل التليفون، وباش نحضّرو حكايات على قياس صغيرك.",
      own: true,
      body: <Account signedIn={!!auth.isSignedIn} loaded={auth.isLoaded} getToken={auth.getToken} onNext={() => go(1)} set={set} />,
    },
    child: {
      title: "احكيلنا على صغيرك",
      can: !!name && !!d.gender && !!d.guardian,
      body: (
        <>
          <Field label="الاسم" value={d.name ?? ""} maxLength={40} autoComplete="off" onChange={(e) => set({ name: e.target.value })} placeholder="كيفاش تناديو عليه في الدار؟" />
          <GenderQuestion value={d.gender} onChange={(gender) => set({ gender })} />
          <div>
            <p className="mb-3 text-lg font-semibold">إنت شكون؟</p>
            <One options={GUARDIANS} value={d.guardian} onChange={(guardian) => set({ guardian })} girl={girl} />
          </div>
        </>
      ),
    },
    age: {
      title: `قدّاش عمر ${name}؟`,
      text: "بالعوام.",
      can: !!d.birthYear,
      peek: "start",
      body: <AgeQuestion year={year} birthYear={d.birthYear} onChange={(birthYear) => set({ birthYear })} />,
    },
    condition: {
      title: `شنوة قالولكم على ${name}؟`,
      text: "تنجّم تختار أكثر من حاجة.",
      can: d.health.conditions.length > 0,
      skip: true,
      body: (
        <>
          <Note>الأجوبة هاذي تقعد في التليفون هذا برك. ما نبعثوها لحتّى حد.</Note>
          <ConditionQuestion health={d.health} onChange={(health) => set({ health })} girl={girl} />
        </>
      ),
    },
    difficulties: {
      title: "فمّا حاجات أخرى صعيبة؟",
      text: "باش نبدّلو التصاور والحركة على حسب راحتو.".replace("راحتو", girl ? "راحتها" : "راحتو"),
      can: d.health.difficulties.length > 0 || !!d.health.allergy.trim(),
      skip: true,
      body: <DifficultyQuestion health={d.health} onChange={(health) => set({ health, grid: undefined, motion: undefined })} girl={girl} />,
    },
    speech: {
      title: girl ? `كيفاش تتكلّم ${name} توّا؟` : `كيفاش يتكلّم ${name} توّا؟`,
      can: !!d.speech,
      peek: "end",
      body: <One options={SPEECH} value={d.speech} onChange={(speech) => set({ speech, grid: undefined })} girl={girl} />,
    },
    touch: {
      title: girl ? "كيفاش تمسّ الشاشة؟" : "كيفاش يمسّ الشاشة؟",
      can: !!d.touch,
      peek: "start",
      body: <One options={TOUCH} value={d.touch} onChange={(touch) => set({ touch, grid: undefined })} girl={girl} />,
    },
    board: {
      title: "قدّاش من تصويرة؟",
      text: "البلايص ما يتبدّلوش، باش اليد تتعلّم وين الكلمة.",
      can: true,
      body: (
        <>
          <GridQuestion value={d.grid ?? advice.grid} advised={advice.grid} onChange={(grid) => set({ grid })} />
          <Toggle on={d.motion ?? advice.motion} onChange={(motion) => set({ motion })} label="الحركة في الشاشة" sub={advice.calm ? "سكّرناها على حسب اللي قلتلنا" : undefined} />
        </>
      ),
    },
    loves: {
      title: girl ? `شنوة تحبّ ${name}؟` : `شنوة يحبّ ${name}؟`,
      text: "نبداو بيهم في اللعب.",
      can: (d.loves ?? []).length > 0,
      skip: true,
      body: <LovesQuestion value={d.loves ?? []} onChange={(loves) => set({ loves })} gender={d.gender ?? "boy"} />,
    },
    pin: {
      title: "الكود متاعك",
      text: girl ? `يحلّ فضاء الوالدين. ${name} ما تستحقّوش باش تحكي.` : `يحلّ فضاء الوالدين. ${name} ما يستحقّوش باش يحكي.`,
      own: true,
      body: <NewPin onDone={finish} />,
    },
    done: { title: "", own: true, body: null },
  };

  if (firstSession && firstSession.pin === app.pin && firstSession.id === auth.sessionId &&
      (!app.ownerId || app.ownerId === auth.userId)) {
    return (
      <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-4 px-5 pt-5 pb-6">
        <h1 className="text-2xl font-bold leading-relaxed">تحبّ تجرّب أوّل حصّة مع فهم؟</h1>
        <CoachHandoff childId={app.ownerId === auth.userId ? app.remote?.childId : undefined} sessionId={firstSession.id} />
        <Btn tone="plain" onClick={() => { setFirstSession(undefined); window.scrollTo(0, 0); }}>
          كمّل من غير الميكرو
        </Btn>
      </main>
    );
  }
  if (finished !== null) return <Done name={finished} onOpen={() => router.replace("/child")} />;
  const s = screens[step];
  return (
    <main className="relative mx-auto flex min-h-dvh max-w-xl flex-col px-5" data-motion="on">
      <header className="flex items-center gap-2 pt-4">
        <IconBtn icon="back" label="ارجع" onClick={() => go(-1)} className="-ms-3" />
        <div className="h-3 flex-1 overflow-hidden rounded-full border-2 border-ink bg-white" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS.length - 1} aria-valuenow={index + 1}>
          <div className="h-full bg-teal transition-[width]" style={{ width: `${((index + 1) / (STEPS.length - 1)) * 100}%` }} />
        </div>
      </header>
      <h1 className="mt-5 text-[26px] font-bold leading-normal">{s.title}</h1>
      {s.text && <p className="mt-1.5 text-lg leading-relaxed text-soft">{s.text}</p>}
      <div className="relative z-10 mt-5 flex flex-col gap-6 pb-6">{s.body}</div>
      <div className="relative -mx-5 min-h-0 flex-1">{s.peek && <Peek key={step} side={s.peek} size={200} className="bottom-2" />}</div>
      {!s.own && (
        <div className="sticky bottom-0 z-20 bg-paper pt-3 pb-6">
          <Btn className="w-full" disabled={!s.can && !s.skip} tone={s.skip && !s.can ? "plain" : "main"} onClick={() => go(1)}>
            {s.skip && !s.can ? "فوّت السؤال" : "كمّل"}
          </Btn>
        </div>
      )}
    </main>
  );
}

function Account({ signedIn, loaded, getToken, onNext, set }: { signedIn: boolean; loaded: boolean; getToken: () => Promise<string | null>; onNext: () => void; set: (d: Partial<Draft>) => void }) {
  const [mode, setMode] = useClerkMode();
  const [found, setFound] = useState<ChildRead[] | null>(null);
  useEffect(() => {
    if (!signedIn) return;
    let live = true;
    api<Page<ChildRead>>(getToken, "/children")
      .then((p) => live && setFound(p.items.filter((c) => c.role === "owner" || c.role === "caregiver")))
      .catch(() => live && setFound([]));
    return () => {
      live = false;
    };
  }, [signedIn, getToken]);

  if (signedIn) {
    if (found === null) return <p className="text-lg text-soft">لحظة...</p>;
    return (
      <>
        <Note>دخلت لحسابك. باهي.</Note>
        {found.map((c) => (
          <Btn
            key={c.id}
            tone="sun"
            onClick={() => {
              const p = c.preferences;
              set({
                name: c.display_name,
                birthYear: c.birth_year ?? undefined,
                speech: c.communication_level ?? undefined,
                gender: p.gender === "girl" ? "girl" : p.gender === "boy" ? "boy" : undefined,
                grid: p.grid === 6 || p.grid === 12 || p.grid === 24 ? p.grid : undefined,
                noAccount: false,
              });
              update({ remote: { childId: c.id, boardId: null, tiles: {} } });
              onNext();
            }}
          >
            رجّع {c.display_name}
          </Btn>
        ))}
        <Btn
          tone={found.length ? "plain" : "main"}
          onClick={() => {
            update({ remote: null });
            onNext();
          }}
        >
          {found.length ? "زيد صغير جديد" : "كمّل"}
        </Btn>
      </>
    );
  }
  if (mode === null || !loaded)
    return (
      <>
        <Btn disabled={!loaded} onClick={() => setMode("up")}>اعمل حساب</Btn>
        <Btn tone="plain" disabled={!loaded} onClick={() => setMode("in")}>عندي حساب</Btn>
        <button
          type="button"
          className="min-h-12 text-lg font-semibold underline underline-offset-8"
          onClick={() => {
            set({ noAccount: true });
            onNext();
          }}
        >
          من بعد. نجرّب توّا.
        </button>
        <p className="text-[15px] leading-relaxed text-soft">بلا حساب، اللوحة تخدم بالكامل، أما الحكايات الجديدة يلزمها حساب.</p>
      </>
    );
  return (
    <div className="flex flex-col items-center gap-4">
      {mode === "up" ? <SignUp routing="hash" signInUrl="/setup" forceRedirectUrl="/setup" /> : <SignIn routing="hash" signUpUrl="/setup" forceRedirectUrl="/setup" />}
      <button type="button" className="min-h-12 text-lg font-semibold underline underline-offset-8" onClick={() => setMode(mode === "up" ? "in" : "up")}>
        {mode === "up" ? "عندي حساب" : "اعمل حساب جديد"}
      </button>
    </div>
  );
}

function Done({ name, onOpen }: { name: string; onOpen: () => void }) {
  const girl = getApp().child?.gender === "girl";
  const { isSignedIn } = useAuth();
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col items-center px-6 pt-10 pb-8">
      <Cheer size={170} />
      <h1 className="mt-4 text-center text-[26px] font-bold leading-normal">لوحة {name} حاضرة</h1>
      <Card className="mt-6 w-full">
        <ol className="flex flex-col gap-4 text-lg leading-relaxed">
          <li>1. امسّ إنت التصاور وإنت تحكي {girl ? "معاها. هكّا تتعلّم منك." : "معاه. هكّا يتعلّم منك."}</li>
          <li>2. استنّى شويّة قبل ما تعاون.</li>
          <li>3. اقبل كلّ كلمة، حتّى «لا» و«يزّي».</li>
        </ol>
      </Card>
      {!isSignedIn && (
        <p className="mt-4 leading-relaxed text-soft">
          باش تفعّل الحوار المباشر مع فهم، ادخل لحسابك من «نتعلّم نحكي» في فضاء الوالدين.
        </p>
      )}
      <div className="flex-1" />
      <Btn className="mt-6 w-full" onClick={onOpen}>حلّ لوحة {name}</Btn>
    </main>
  );
}
