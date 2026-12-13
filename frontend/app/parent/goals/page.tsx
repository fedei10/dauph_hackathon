"use client";
import { useAuth } from "@clerk/nextjs";
import { useCallback, useEffect, useRef, useState } from "react";
import { NeedsAccount } from "@/components/account";
import { Btn, Card, Choice, cx, H2, MiniPic, Note, Page } from "@/components/ui";
import { api, ApiError, type Run } from "@/lib/api";
import { loadBoard, loadContent, sync } from "@/lib/sync";
import { getApp, update, useApp } from "@/lib/store";
import { serverPicture } from "@/lib/words";

const EXAMPLES = {
  boy: ["يطلب الماء بالكلام", "يقول وين يوجعو", "يقول «يزّي» في بلاصة العياط", "يغسل يديه وحدو"],
  girl: ["تطلب الماء بالكلام", "تقول وين يوجعها", "تقول «يزّي» في بلاصة العياط", "تغسل يديها وحدها"],
};
// What the server reports, in order. Drafting is one model call chain, so it has no finer progress.
const STAGES: { label: string; on: string[] }[] = [
  { label: "استلمنا الهدف", on: ["queued"] },
  { label: "نكتبو الخطّة والحكاية والتمارين", on: ["running"] },
  { label: "حاضرة للمراجعة متاعك", on: ["awaiting_approval"] },
  { label: "نحطّوها في اللوحة", on: ["publishing"] },
];
const failText = (e: unknown) =>
  e instanceof ApiError && e.status === 0 ? "السيرفر ما يجاوبش. شوف الأنترنات وعاود جرّب." : e instanceof ApiError && e.status === 401 ? "يلزمك تدخل لحسابك من جديد." : "فمّا مشكلة. عاود جرّب.";

export default function Goals() {
  return (
    <Page title="الأهداف">
      <NeedsAccount why="قلّنا شنوة تحبّو تتعلّمو، ونحضّرولكم حكاية وتمارين على قياسكم. يلزم حساب وأنترنات.">
        <Plan />
      </NeedsAccount>
    </Page>
  );
}

function Plan() {
  const { getToken } = useAuth();
  const { child, run: runId } = useApp();
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState("");
  const pending = useRef<{ key: string; id: string } | null>(null);
  const [goal, setGoal] = useState("");
  const [kind, setKind] = useState<"practice" | "routine">("practice");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const girl = child!.gender === "girl";

  const finish = useCallback(
    async () => {
      try {
        await Promise.all([loadBoard(getToken), loadContent(getToken)]);
        update({ run: null });
        setDone(true);
      } catch (e) {
        setError(failText(e));
      }
    },
    [getToken],
  );

  // The plan takes a minute or two: ask every two seconds until the parent has something to decide.
  useEffect(() => {
    if (!runId) return;
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const ask = async () => {
      try {
        const r = await api<Run>(getToken, `/agents/runs/${runId}`);
        if (!live) return;
        setRun(r);
        setError("");
        if (r.status === "completed") { await finish(); if (!getApp().run) return; }
        if (r.status === "rejected") return update({ run: null });
        if (r.status === "awaiting_approval" || r.status === "failed") return;
      } catch (e) {
        if (!live) return;
        if (e instanceof ApiError && e.status === 404) return update({ run: null });
        setError(failText(e));
      }
      timer = setTimeout(ask, 2000);
    };
    void ask();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [runId, busy, getToken, finish]);

  async function start() {
    setBusy(true);
    setError("");
    setDone(false);
    try {
      await sync(getToken);
      const remote = getApp().remote;
      if (!remote) throw new ApiError(0, "offline");
      const key = JSON.stringify([remote.childId, goal.trim(), kind]);
      if (pending.current?.key !== key) pending.current = { key, id: crypto.randomUUID() };
      const r = await api<Run>(getToken, "/agents/plan", { body: { child_id: remote.childId, goal: goal.trim(), kind, request_id: pending.current.id } });
      pending.current = null;
      setRun(r);
      update({ run: r.run_id });
      setGoal("");
    } catch (e) {
      setError(failText(e));
    }
    setBusy(false);
  }
  async function decide(what: "approve" | "reject" | "revise" | "complete-media", feedback = "") {
    if (!run) return;
    setBusy(true);
    setError("");
    try {
      setRun(await api<Run>(getToken, `/agents/runs/${run.run_id}/${what}`, { body: { draft_version: run.draft_version, feedback } }));
    } catch (e) {
      setError(failText(e));
    }
    setBusy(false);
  }

  const note = error && <Note tone="coral">{error}</Note>;
  if (runId && run?.status === "failed")
    return (
      <>
        <Note tone="coral">
          {/* Only a validation failure is about the goal's wording; anything else is the AI service. */}
          {run.error?.startsWith("Validation failed")
            ? "ما نجمناش نحضّرو الخطّة. عاود اكتب الهدف بكلمات أسهل."
            : "الخدمة مشغولة توّا. استنّى شويّة دقايق وعاود جرّب."}
        </Note>
        <Btn onClick={() => { update({ run: null }); setRun(null); }}>عاود من جديد</Btn>
      </>
    );
  if (runId && run?.status === "awaiting_approval" && run.plan) return <Review run={run} busy={busy} note={note} onDecide={decide} />;
  // Status unknown until the server answers: say so, instead of claiming the plan is being prepared.
  if (runId && !run)
    return (
      <div role="status" className="flex flex-col gap-4">
        <p className="text-xl font-semibold">{error ? "ما نجمناش نوصلو للسيرفر" : "نشوفو وين وصلت الخطّة..."}</p>
        {error && <p className="text-lg leading-relaxed text-soft">نعاودو نجرّبو وحدنا كل زوز ثواني. الخطّة محفوظة، ما تضيعش.</p>}
      </div>
    );
  if (runId && run?.status === "awaiting_approval")
    return (
      <>
        <Note tone="coral">الخطّة حاضرة أما ما نجمناش نقراوها. عاود من جديد.</Note>
        <Btn onClick={() => { update({ run: null }); setRun(null); }}>عاود من جديد</Btn>
      </>
    );
  if (runId) {
    // Real stages from the server, not a fake percentage.
    const at = STAGES.findIndex((s) => s.on.includes(run!.status));
    return (
      <div role="status" className="flex flex-col gap-4">
        <ol className="flex flex-col gap-3">
          {STAGES.map((s, i) => (
            <li key={s.label} className={cx("flex items-center gap-3 text-lg", i > at && "text-soft")}>
              <span className={cx("grid size-7 shrink-0 place-items-center rounded-full border-2 border-ink text-sm font-bold", i < at ? "bg-teal" : i === at ? "animate-pulse bg-sun" : "bg-white")}>{i < at ? "✓" : i + 1}</span>
              <span className={cx(i === at && "font-semibold")}>{s.label}</span>
            </li>
          ))}
        </ol>
        <p className="text-lg leading-relaxed text-soft">دقيقة ولا زوز. تنجّم تخرج، نكمّلو وحدنا. ما يوصل شي لـ{child!.name} قبل ما توافق إنت.</p>
        {note}
      </div>
    );
  }
  return (
    <>
      {done && <Note>حاضرة. تلقاو الحكاية في «حكاياتي» والتمارين في «نلعب».</Note>}
      <label className="block">
        <span className="mb-2 block text-lg font-semibold">{girl ? "شنوة تحبّها تتعلّم؟" : "شنوة تحبّو يتعلّم؟"}</span>
        <textarea value={goal} onChange={(e) => setGoal(e.target.value)} maxLength={500} rows={3} className="w-full rounded-2xl border-3 border-ink bg-white p-4 text-lg leading-relaxed" />
        <span className="mt-1 block text-[15px] text-soft">الجملة هاذي تمشي للسيرفر. ما تكتبش فيها حاجات على المرض.</span>
      </label>
      <div className="flex flex-col items-start gap-1">
        {EXAMPLES[child!.gender].map((x) => (
          <button key={x} type="button" onClick={() => setGoal(x)} className="min-h-11 text-start text-lg underline decoration-teal decoration-3 underline-offset-8">
            {x}
          </button>
        ))}
      </div>
      <div role="radiogroup" className="flex flex-col gap-3">
        <Choice on={kind === "practice"} onClick={() => setKind("practice")}>حكاية وتمارين</Choice>
        <Choice on={kind === "routine"} onClick={() => setKind("routine")}>خطوات نهار</Choice>
      </div>
      {note}
      <Btn disabled={!goal.trim() || busy} onClick={start}>{busy ? "لحظة..." : "حضّر الخطّة"}</Btn>
    </>
  );
}

function Review({ run, busy, note, onDecide }: { run: Run; busy: boolean; note: React.ReactNode; onDecide: (w: "approve" | "reject" | "revise" | "complete-media", f?: string) => void }) {
  const { child } = useApp();
  const [feedback, setFeedback] = useState<string | null>(null);
  const plan = run.plan!;
  const g = child!.gender;
  if (run.needs_revision) return (
    <>
      <Note tone="coral">الخطّة هاذي ما تجاوبش على طلبك. نعاودو نحضّروها بنفس الهدف ونزيدو الكلمات والتصاور الناقصة.</Note>
      {note}
      <Btn disabled={busy} onClick={() => onDecide("revise", "حافظ على نفس الهدف وزيد الكلمات الناقصة مع تصاورها وحكاية قصيرة.")}>عاود حضّر الخطّة</Btn>
      <Btn tone="plain" disabled={busy} onClick={() => onDecide("reject")}>ما نحبّهاش</Btn>
    </>
  );
  return (
    <>
      <p className="text-lg leading-relaxed">اقرا كل شي قبل ما توافق. تنجّم تبدّل ولا ترفض.</p>
      {plan.media_requirements.length > 0 && (
        <>
          <Note tone="coral">مازالت ناقصة تصويرة لـ {plan.media_requirements.join("، ")}.</Note>
          {run.media_blocker ? (
            <Note tone="coral">
              {run.media_blocker === "disabled" ? "توليد التصاور موش مفعّل توّا." : "عدد التصاور المسموح بيه توّا صفر."}
              {" "}تنجّم تبدّل الخطّة وتختار كلمات عندها تصاور.
            </Note>
          ) : (
            <Btn disabled={busy} onClick={() => onDecide("complete-media")}>كمّل التصاور الناقصة</Btn>
          )}
        </>
      )}
      {plan.proposed_vocabulary.length + plan.reused_vocabulary.length > 0 && (
        <section>
          <H2>الكلمات</H2>
          <ul className="mt-2 flex flex-wrap gap-4">
            {[...plan.proposed_vocabulary, ...plan.reused_vocabulary].map((v) => (
              <li key={v.label} className="flex items-center gap-2 text-lg font-semibold">
                <MiniPic src={serverPicture(v, g).img} pictogramId={serverPicture(v, g).pictogramId} /> {v.label}
              </li>
            ))}
          </ul>
        </section>
      )}
      {plan.stories.map((s) => (
        <section key={s.id}>
          <H2>{s.kind === "routine" ? "الخطوات" : "الحكاية"}: {s.title}</H2>
          <ol className="mt-2 flex flex-col gap-3">
            {s.pages.map((p, i) => (
              <li key={i} className="flex items-center gap-3 text-lg leading-relaxed">
                <MiniPic src={serverPicture(p, g).img} pictogramId={serverPicture(p, g).pictogramId} />
                <span className="flex-1">{p.text}</span>
              </li>
            ))}
          </ol>
        </section>
      ))}
      {plan.exercises.length > 0 && (
        <section>
          <H2>التمارين</H2>
          <ul className="mt-2 flex flex-col gap-4">
            {plan.exercises.map((e) => (
              <li key={e.id}>
                <p className="text-lg leading-relaxed">{e.instruction}</p>
                <div className="mt-1 flex flex-wrap gap-2">
                  {e.choices.map((c, i) => (
                    <span key={i} className={cx("flex items-center gap-1.5 rounded-xl border-2 pe-3 font-semibold", i === e.correct_choice_index ? "border-ink" : "border-transparent")}>
                      <MiniPic src={serverPicture(c, g).img} pictogramId={serverPicture(c, g).pictogramId} size={44} /> {c.label}
                    </span>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      {note}
      {feedback === null ? (
        <div className="flex flex-col gap-3">
          <Btn disabled={busy || plan.media_requirements.length > 0} icon="check" onClick={() => onDecide("approve")}>موافق، حطّها</Btn>
          <Btn disabled={busy} tone="plain" onClick={() => setFeedback("")}>بدّل فيها حاجة</Btn>
          <button type="button" disabled={busy} onClick={() => onDecide("reject")} className="min-h-12 text-lg font-semibold underline underline-offset-8">ما نحبّهاش</button>
        </div>
      ) : (
        <Card className="flex flex-col gap-3">
          <label>
            <span className="mb-2 block text-lg font-semibold">شنوة نبدّلو؟</span>
            <textarea value={feedback} onChange={(e) => setFeedback(e.target.value)} maxLength={500} rows={3} className="w-full rounded-2xl border-3 border-ink bg-paper p-3 text-lg" />
          </label>
          <Btn disabled={busy || !feedback.trim()} onClick={() => onDecide("revise", feedback.trim())}>ابعث التبديل</Btn>
          <Btn tone="plain" onClick={() => setFeedback(null)}>ارجع</Btn>
        </Card>
      )}
    </>
  );
}
