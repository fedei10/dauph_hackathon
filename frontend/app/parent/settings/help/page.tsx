import { Page } from "@/components/ui";

const QUESTIONS = [
  ["صغيري يضغط على كل شي. عادي؟", "عادي برشا. هكّا يكتشف شنوة تعمل كل تصويرة. جاوبو كيما كان قصدها."],
  ["اللوحة تخلّيه ما يتكلّمش؟", "لا. الدراسات ما لقاوش اللي اللوحة توقّف الكلام. خلّيه يستعمل الزوز."],
  ["قدّاش من وقت في النهار؟", "ما فمّاش وقت محدّد. خلّيوها قريبة ديما: في الماكلة، في اللعب، في الكرهبة."],
  ["الصوت ما يخدمش", "طلّع الصوت في التليفون، وشوف زرّ السكات."],
  ["تخدم بلا أنترنات؟", "إيه. الكلمات والحكايات اللي في التطبيق يخدمو. الكلمات اللي تزيدهم إنت يلزمهم أنترنات أول مرّة."],
  ["فهم يعوّض الأخصائي؟", "لا. هو يعاون في الدار. كان عندك سؤال على صحّة صغيرك، اسأل الطبيب ولا أخصائي النطق."],
];
export default function Help() {
  return (
    <Page title="المعاونة" back="/parent/settings">
      <div className="flex flex-col divide-y-2 divide-ink/15">
        {QUESTIONS.map(([q, a]) => (
          <details key={q} className="py-2">
            <summary className="min-h-12 cursor-pointer py-2 text-lg font-semibold leading-relaxed">{q}</summary>
            <p className="pb-3 text-lg leading-relaxed text-soft">{a}</p>
          </details>
        ))}
      </div>
    </Page>
  );
}
