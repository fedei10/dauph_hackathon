/** Answers offered to the parent. They adapt the app; they are never a diagnosis and never leave the device. */
export type Option = { id: string; label: string; sub?: string };

export const CONDITIONS: Option[] = [
  { id: "autism", label: "التوحّد" },
  { id: "speech-delay", label: "تأخّر في الكلام" },
  { id: "apraxia", label: "صعوبة في النطق", sub: "يعرف شنوة يحبّ يقول، أما الكلمة ما تخرجش" },
  { id: "down", label: "متلازمة داون" },
  { id: "cp", label: "شلل دماغي" },
  { id: "intellectual", label: "إعاقة ذهنية" },
  { id: "other", label: "حاجة أخرى" },
];
/** These two exclude every other answer. */
export const CONDITION_ALONE: Option[] = [
  { id: "unknown", label: "مازلنا ما نعرفوش" },
  { id: "private", label: "ما نحبّش نجاوب" },
];
export const DIFFICULTIES: Option[] = [
  { id: "hearing", label: "السمع" },
  { id: "vision", label: "الشوفان" },
  { id: "hands", label: "حركة اليدين", sub: "صعيب عليه يمسّ بلاصة صغيرة" },
  { id: "walking", label: "المشي" },
  { id: "noise", label: "الحسّ القوي يقلّقو" },
  { id: "light", label: "الضوّ والحركة يقلّقوه" },
  { id: "epilepsy", label: "الصرع" },
  { id: "sleep", label: "النوم" },
  { id: "food", label: "الماكلة" },
  { id: "focus", label: "التركيز" },
];
export const SPEECH: Option[] = [
  { id: "non_verbal", label: "ما يتكلّمش" },
  { id: "emerging", label: "يقول كلمات قليلة" },
  { id: "developing", label: "يقول جمل قصار" },
  { id: "unclear", label: "يتكلّم، أما صعيب باش نفهموه" },
];
export const TOUCH: Option[] = [
  { id: "easy", label: "يمسّ وحدو بالساهل" },
  { id: "misses", label: "يمسّ وحدو، أما يغلط في البلاصة" },
  { id: "helped", label: "يلزمو شكون يعاونو" },
];
export const GUARDIANS: Option[] = [
  { id: "mother", label: "أمّو" },
  { id: "father", label: "بوه" },
  { id: "family", label: "من العايلة" },
  { id: "other", label: "شخص آخر يتلهّى بيه" },
];

/** First settings, worked out from the answers. The parent sees them and can change them. */
export function advise(a: { touch?: string; speech?: string; birthYear?: number; difficulties: string[] }, year: number) {
  const age = a.birthYear ? year - a.birthYear : 6;
  const big = a.touch === "helped" || a.touch === "misses" || a.difficulties.includes("hands") || a.difficulties.includes("vision") || age <= 3;
  const calm = a.difficulties.some((d) => ["light", "epilepsy", "noise"].includes(d));
  return { grid: big ? 6 : a.speech === "developing" && age >= 8 ? 24 : 12, motion: !calm, big, calm } as { grid: 6 | 12 | 24; motion: boolean; big: boolean; calm: boolean };
}
/** Swaps "he" for "she" in the questions. */
export function forGender(text: string, girl: boolean) {
  if (!girl) return text;
  const pairs: [string, string][] = [
    ["يتكلّمش", "تتكلّمش"], ["يتكلّم", "تتكلّم"], ["يقول", "تقول"], ["نفهموه", "نفهموها"], ["يمسّ", "تمسّ"], ["وحدو", "وحدها"],
    ["يغلط", "تغلط"], ["يلزمو", "يلزمها"], ["يعاونو", "يعاونها"], ["أمّو", "أمّها"], ["بوه", "بوها"], ["يتلهّى بيه", "يتلهّى بيها"],
    ["يعرف", "تعرف"], ["يحبّ", "تحبّ"], ["عليه", "عليها"], ["يقلّقو", "يقلّقها"], ["يقلّقوه", "يقلّقوها"],
  ];
  return text.split(/(\s+|،)/).map((w) => pairs.find(([m]) => m === w)?.[1] ?? w).join("");
}
