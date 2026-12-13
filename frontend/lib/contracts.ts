import { z } from "zod";
import type { components } from "./generated";

type Schema = components["schemas"];
const id = z.uuid();
const count = z.int().nonnegative();
const outcome = z.enum(["recognized", "close", "other_word", "uncertain", "no_speech", "too_quiet", "too_short"]) satisfies z.ZodType<Schema["PracticeResult"]["outcome"]>;
const symbol = z.object({
  label: z.string(), glyph: z.string().nullable(), pictogram_id: id.nullish(), image_path: z.string().nullish(),
});
const story = z.object({
  id, title: z.string(), kind: z.enum(["story", "routine"]),
  pages: z.array(symbol.extend({ text: z.string(), narration: z.string(), audio_id: id.nullish() })).min(1),
});
const exercise = z.object({
  id, instruction: z.string(), target_word: z.string(), choices: z.array(symbol).min(2),
  correct_choice_index: count, audio_id: id.nullish(),
}).refine(e => e.choices[e.correct_choice_index]?.label === e.target_word);
const run = z.object({
  run_id: id, status: z.enum(["queued", "running", "awaiting_approval", "publishing", "completed", "rejected", "failed"]),
  draft_version: z.int().positive().nullable(), error: z.string().nullable(),
  needs_revision: z.boolean().optional(), media_blocker: z.enum(["disabled", "zero_limit"]).nullish(),
  plan: z.object({
    objective: z.string(), reused_vocabulary: z.array(symbol),
    proposed_vocabulary: z.array(symbol.extend({ category: z.string(), french: z.string() })),
    stories: z.array(story), exercises: z.array(exercise), media_requirements: z.array(z.string()),
  }).nullable(),
}).refine(r => r.status !== "awaiting_approval" || (r.plan !== null && r.draft_version !== null));

const target = symbol.partial({ glyph: true }).extend({
  vocabulary_id: id.nullish(), audio_id: id.nullish(), difficulty: z.enum(["word", "phrase"]), from_goal: z.boolean(),
});
const attempt = z.object({
  attempt_id: id, outcome, judge: z.enum(["rules", "ai", "caregiver"]),
  quality: z.object({ seconds: z.number(), peak_db: z.number(), clipped: z.number() }), next: target.nullable(),
});
const review = z.object({
  attempt_id: id, label: z.string(), outcome, heard: z.string(), occurred_at: z.iso.datetime({ offset: true }),
}) satisfies z.ZodType<Schema["ReviewItem"]>;
const summary = z.object({
  words: z.array(z.object({
    label: z.string(), attempts: count, recognized: count, close: count, other_word: count,
    box: count.max(4), due: z.boolean(), accepted_pronunciations: count,
  })),
  coach_agreement: z.object({ reviewed: count, agreed: count }),
});
const rules: [RegExp, z.ZodType][] = [
  [/^\/agents\/(plan|runs\/)/, run],
  [/^\/speech\/practice\/[^/]+$/, z.array(target)],
  [/^\/speech\/practice\/[^/]+\/attempts$/, attempt],
  [/^\/speech\/practice\/[^/]+\/review$/, z.array(review)],
  [/^\/speech\/practice\/[^/]+\/review\/[^/]+$/, z.object({ attempt_id: id, said_it: z.boolean() })],
  [/^\/speech\/practice\/[^/]+\/summary$/, summary],
  [/^\/children\/[^/]+\/stories$/, z.object({ items: z.array(story) })],
  [/^\/children\/[^/]+\/exercises$/, z.object({ items: z.array(exercise) })],
];
const envelope = z.object({ code: z.int(), message: z.string(), data: z.unknown() });

export function validResponse(path: string, status: number, value: unknown): boolean {
  const parsed = envelope.safeParse(value);
  if (!parsed.success || parsed.data.code !== status || parsed.data.data === undefined) return false;
  const route = path.split("?")[0];
  const rule = rules.find(([pattern]) => pattern.test(route));
  return !rule || rule[1].safeParse(parsed.data.data).success;
}
export type Run = z.infer<typeof run>;
export type RunStatus = Run["status"];
