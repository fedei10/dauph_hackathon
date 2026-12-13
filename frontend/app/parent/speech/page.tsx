"use client";
/**
 * Caregiver side of the speech coach: confirm a few attempts ("did the child say it?") and see
 * per-word progress. A "yes" teaches the coach how this child says the word; answers also
 * measure how often the coach agrees with the family. Shown only to caregivers — the child
 * never sees what the recogniser heard.
 */
import { useAuth } from "@clerk/nextjs";
import { useCallback, useEffect, useState } from "react";
import { NeedsAccount } from "@/components/account";
import { Btn, Card, cx, H2, Note, Page } from "@/components/ui";
import { api } from "@/lib/api";
import { count } from "@/lib/report";
import { useApp } from "@/lib/store";

type Review = { attempt_id: string; label: string; outcome: string; heard: string; occurred_at: string };
type Word = { label: string; attempts: number; recognized: number; close: number; other_word: number; box: number; due: boolean; accepted_pronunciations: number };
type Summary = { words: Word[]; coach_agreement: { reviewed: number; agreed: number } };
const COACH: Record<string, string> = { close: "قال إلّي قريب", other_word: "قال إلّي كلمة أخرى", uncertain: "ما كانش متأكّد", recognized: "قال إلّي قالها" };

export default function Speech() {
  return (
    <Page title="نتعلّم نحكي" back="/parent">
      <NeedsAccount why="الكوتش يسمع ويتعلّم من إجاباتكم. يلزم حساب وأنترنات.">
        <Coach />
      </NeedsAccount>
    </Page>
  );
}

function Coach() {
  const { getToken } = useAuth();
  const { child, remote } = useApp();
  const childId = remote?.childId;
  const girl = child!.gender === "girl";
  const [queue, setQueue] = useState<Review[] | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(
    () =>
      Promise.all([api<Review[]>(getToken, `/speech/practice/${childId}/review`), api<Summary>(getToken, `/speech/practice/${childId}/summary`)]).then(
        ([q, s]) => {
          setQueue(q);
          setSummary(s);
        },
        () => setError("ما نجمناش نجيبو التمارين. عاود جرّب."),
      ),
    [childId, getToken],
  );
  useEffect(() => {
    if (childId) void load();
  }, [childId, load]);

  async function answer(r: Review, saidIt: boolean) {
    setQueue((q) => q?.filter((x) => x.attempt_id !== r.attempt_id) ?? null);
    try {
      await api(getToken, `/speech/practice/${childId}/review/${r.attempt_id}`, { body: { said_it: saidIt } });
      void load();
    } catch {
      setError("ما تسجّلش. عاود جرّب.");
      void load();
    }
  }

  if (!childId) return <Note>كي تربطو الحساب، تلقاو هنا التمارين متاع النطق.</Note>;
  if (!queue || !summary) return error ? <Note tone="coral">{error}</Note> : <p className="text-soft">...</p>;
  const { reviewed, agreed } = summary.coach_agreement;
  return (
    <div className="flex flex-col gap-6 pb-8">
      {error && <Note tone="coral">{error}</Note>}
      <section className="flex flex-col gap-3">
        <H2>{girl ? "قالتها ولّا لا؟" : "قالها ولّا لا؟"}</H2>
        {queue.length === 0 ? (
          <p className="text-soft">ما فمّا شي يستنّى. كي يتمرّن، تلقاو هنا المحاولات اللي الكوتش ما كانش متأكّد منها.</p>
        ) : (
          <>
            <p className="leading-relaxed text-soft">إنتوما تعرفو كيفاش {girl ? "تحكي" : "يحكي"}. كي تقولو «إيه»، الكوتش يقبل هالنطق المرّة الجاية.</p>
            {queue.map((r) => (
              <Card key={r.attempt_id} className="flex flex-col gap-3">
                <p className="text-lg leading-relaxed">
                  {girl ? "حاولت" : "حاول"} {girl ? "تقول" : "يقول"} <b className="text-2xl">«{r.label}»</b>
                  <br />
                  <span className="text-soft">
                    الكوتش {COACH[r.outcome] ?? COACH.uncertain} — سمع: «{r.heard}»
                  </span>
                </p>
                <div className="grid grid-cols-2 gap-3">
                  <Btn className="h-14" onClick={() => answer(r, true)}>
                    إيه {girl ? "قالتها" : "قالها"}
                  </Btn>
                  <Btn tone="plain" className="h-14" onClick={() => answer(r, false)}>
                    لا
                  </Btn>
                </div>
              </Card>
            ))}
          </>
        )}
      </section>

      {summary.words.length > 0 && (
        <section className="flex flex-col gap-3">
          <H2>الكلمات</H2>
          <ul className="flex flex-col gap-3">
            {summary.words.map((w) => (
              <li key={w.label} className="flex items-center gap-3 text-lg">
                <span className="flex-1 font-semibold">{w.label}</span>
                <span className="text-soft">
                  {count(w.recognized, "مرّة", "مرّتين", "مرّات")} من {w.attempts}
                </span>
                {/* Spaced-repetition box: one dot per success in a row (max 4). */}
                <span aria-label={`${w.box} من 4`} className="flex gap-1">
                  {[1, 2, 3, 4].map((i) => (
                    <span key={i} className={cx("size-2.5 rounded-full", i <= w.box ? "bg-teal" : "bg-ink/15")} />
                  ))}
                </span>
              </li>
            ))}
          </ul>
          <p className="text-sm leading-relaxed text-soft">النقاط: قدّاش من مرّة تبّع {girl ? "قالتها" : "قالها"}. الكلمات اللي {girl ? "تعرفها" : "يعرفها"} ترجع بعد أيّام، والصعيبة ترجع قبل.</p>
        </section>
      )}

      {reviewed > 0 && (
        <Card tone="bg-sun-soft">
          <p className="leading-relaxed">
            الكوتش وافقكم في {agreed} من {reviewed}. إجاباتكم تعاونو باش يولّي أدقّ.
          </p>
        </Card>
      )}
    </div>
  );
}
