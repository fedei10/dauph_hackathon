"use client";
/** Questions shared by the first setup and the settings. */
import { CONDITIONS, CONDITION_ALONE, DIFFICULTIES, forGender, type Option } from "@/lib/health";
import type { Child, Health } from "@/lib/store";
import { LOVES, word, type Gender, type Grid } from "@/lib/words";
import { Choice, cx, Field, Pic } from "./ui";
import { Icon } from "./icon";
import { say } from "@/lib/speech";
import { SAY } from "@/lib/copy";

export function One({ options, value, onChange, girl }: { options: Option[]; value?: string; onChange: (v: string) => void; girl: boolean }) {
  return (
    <div role="radiogroup" className="flex flex-col gap-3">
      {options.map((o) => (
        <Choice key={o.id} on={value === o.id} onClick={() => onChange(o.id)} sub={o.sub && forGender(o.sub, girl)}>
          {forGender(o.label, girl)}
        </Choice>
      ))}
    </div>
  );
}
export function ConditionQuestion({ health, onChange, girl }: { health: Health; onChange: (h: Health) => void; girl: boolean }) {
  const alone = CONDITION_ALONE.map((o) => o.id);
  const flip = (id: string) => {
    const has = health.conditions.includes(id);
    const conditions = has
      ? health.conditions.filter((x) => x !== id)
      : alone.includes(id) ? [id] : [...health.conditions.filter((x) => !alone.includes(x)), id];
    onChange({ ...health, conditions });
  };
  return (
    <div className="flex flex-col gap-3">
      {[...CONDITIONS, ...CONDITION_ALONE].map((o) => (
        <div key={o.id} className="flex flex-col gap-3">
          <Choice multi on={health.conditions.includes(o.id)} onClick={() => flip(o.id)} sub={o.sub && forGender(o.sub, girl)}>
            {o.label}
          </Choice>
          {o.id === "other" && health.conditions.includes("other") && (
            <Field label="شنوة بالضبط؟" value={health.conditionOther} maxLength={120} onChange={(e) => onChange({ ...health, conditionOther: e.target.value })} />
          )}
        </div>
      ))}
    </div>
  );
}
export function DifficultyQuestion({ health, onChange, girl }: { health: Health; onChange: (h: Health) => void; girl: boolean }) {
  return (
    <div className="flex flex-col gap-3">
      {DIFFICULTIES.map((o) => (
        <Choice
          key={o.id}
          multi
          on={health.difficulties.includes(o.id)}
          sub={o.sub && forGender(o.sub, girl)}
          onClick={() =>
            onChange({ ...health, difficulties: health.difficulties.includes(o.id) ? health.difficulties.filter((x) => x !== o.id) : [...health.difficulties, o.id] })
          }
        >
          {forGender(o.label, girl)}
        </Choice>
      ))}
      <Field label="فمّا حساسية من حاجة؟" hint="موش لازم" placeholder="مثلا: الحليب، الدواء..." maxLength={160} value={health.allergy} onChange={(e) => onChange({ ...health, allergy: e.target.value })} />
    </div>
  );
}
export function GridQuestion({ value, onChange, advised }: { value: Grid; onChange: (g: Grid) => void; advised?: Grid }) {
  const items: [Grid, string, string, string][] = [
    [6, "6 تصاور كبار", "للكلمات الأولى", "grid-cols-2"],
    [12, "12 تصويرة", "للجمل الصغار", "grid-cols-3"],
    [24, "24 تصويرة", "أحسن في التابلات", "grid-cols-4"],
  ];
  return (
    <div role="radiogroup" className="flex flex-col gap-3">
      {items.map(([n, label, sub, cols]) => (
        <Choice
          key={n}
          on={value === n}
          onClick={() => onChange(n)}
          sub={advised === n ? `${sub}. هذا اللي ننصحو بيه.` : sub}
          pic={
            <span className={cx("grid h-20 w-14 shrink-0 gap-0.5", cols)} aria-hidden>
              {Array.from({ length: n }, (_, i) => (
                <span key={i} className={cx("rounded-[3px] border border-ink", ["bg-teal-soft", "bg-pink-soft", "bg-coral-soft"][i % 3])} />
              ))}
            </span>
          }
        >
          {label}
        </Choice>
      ))}
    </div>
  );
}
export function VoiceQuestion({ value, onChange }: { value: Child["voice"]; onChange: (v: Child["voice"]) => void }) {
  return (
    <div role="radiogroup" className="flex flex-col gap-3">
      {([["reem", "صوت مرا"], ["hedi", "صوت راجل"]] as const).map(([id, label]) => (
        <Choice
          key={id}
          on={value === id}
          pic={<Icon name="sound" size={30} />}
          sub="اضغط باش تسمعو"
          onClick={() => {
            onChange(id);
            void say(SAY.listenVoice, id);
          }}
        >
          {label}
        </Choice>
      ))}
    </div>
  );
}
type Picks = { value: string[]; onChange: (v: string[]) => void; gender: Gender };
export const LovesQuestion = (p: Picks) => <PicGrid ids={LOVES} {...p} />;
/** Several words picked by their picture. */
export function PicGrid({ ids, value, onChange, gender }: Picks & { ids: readonly string[] }) {
  return (
    <div className="grid grid-cols-3 gap-3">
      {ids.map((id) => {
        const w = word(id, gender);
        const on = value.includes(id);
        return (
          <button
            key={id}
            type="button"
            role="checkbox"
            aria-checked={on}
            onClick={() => onChange(on ? value.filter((x) => x !== id) : [...value, id])}
            className={cx("flex flex-col items-center rounded-2xl border-3 border-ink p-2 text-[15px] font-semibold", on ? "bg-sun" : "bg-white")}
          >
            <Pic src={w.img} size={60} />
            {w.text}
          </button>
        );
      })}
    </div>
  );
}
export function GenderQuestion({ value, onChange }: { value?: Gender; onChange: (g: Gender) => void }) {
  return (
    <div role="radiogroup" className="grid grid-cols-2 gap-3">
      {([["boy", "ولد"], ["girl", "بنيّة"]] as const).map(([id, label]) => (
        <button
          key={id}
          type="button"
          role="radio"
          aria-checked={value === id}
          onClick={() => onChange(id)}
          className={cx("flex flex-col items-center rounded-2xl border-3 border-ink pt-2 pb-1 text-lg font-bold", value === id ? "bg-sun" : "bg-white")}
        >
          <Pic src={word("ana", id).img} size={92} />
          {label}
        </button>
      ))}
    </div>
  );
}
export function AgeQuestion({ birthYear, onChange, year }: { birthYear?: number; onChange: (y: number) => void; year: number }) {
  return (
    <div role="radiogroup" className="grid grid-cols-4 gap-3" dir="ltr">
      {Array.from({ length: 12 }, (_, i) => i + 2).map((age) => (
        <button
          key={age}
          type="button"
          role="radio"
          aria-checked={birthYear === year - age}
          onClick={() => onChange(year - age)}
          className={cx("h-16 rounded-2xl border-3 border-ink text-2xl font-bold", birthYear === year - age ? "bg-sun" : "bg-white")}
        >
          {age}
        </button>
      ))}
    </div>
  );
}
