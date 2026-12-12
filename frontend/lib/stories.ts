import type { Gender } from "./words";
export type StoryPage = { text: string; pics: string[] };
export type Story = { id: string; title: string; cover: string; pages: StoryPage[] };

/** Short stories shipped with the app, so the child has some without internet. */
export const STORIES: Story[] = [
  {
    id: "help",
    title: "نطلب المعاونة",
    cover: "help",
    pages: [
      { text: "أنا في القسم مع المعلمة.", pics: ["ana", "teacher"] },
      { text: "مرّات ما نفهمش التمرين. عادي.", pics: ["confused"] },
      { text: "نهزّ يدّي ونقول: عاوني.", pics: ["help"] },
      { text: "المعلمة تجي وتعاوني.", pics: ["teacher", "happy"] },
    ],
  },
  {
    id: "teeth",
    title: "نغسل سنّي",
    cover: "brushteeth",
    pages: [
      { text: "كلينا. توّا وقت السنّين.", pics: ["eat"] },
      { text: "نغسل سنّي بالشويّة.", pics: ["brushteeth"] },
      { text: "نشلّل فمّي بالماء.", pics: ["water"] },
      { text: "سنّي نظاف. باهي!", pics: ["happy"] },
    ],
  },
  {
    id: "doctor",
    title: "نمشي للطبيب",
    cover: "doctor",
    pages: [
      { text: "اليوم نمشي للطبيب مع ماما.", pics: ["mama", "doctor"] },
      { text: "الطبيب يشوف وين يوجعني.", pics: ["hurt"] },
      { text: "كان نخاف، نقول: خايف.", pics: ["scared"] },
      { text: "كمّلنا. نرجعو للدار.", pics: ["home"] },
    ],
  },
];
export function storyText(text: string, g: Gender) {
  return g === "girl" ? text.replace("خايف.", "خايفة.") : text;
}
