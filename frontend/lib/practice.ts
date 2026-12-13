import { api, type GetToken } from "./api";
import { SAY } from "./copy";
import type { components } from "@/lib/generated";
export type Target = Pick<components["schemas"]["PracticeTarget"], "label" | "vocabulary_id" | "pictogram_id" | "image_path" | "glyph" | "audio_id">;
export type Outcome = components["schemas"]["PracticeResult"]["outcome"];
// One supportive line per outcome. What the recogniser heard is never shown or said to the
// child: a misheard attempt can come back as a hurtful word.
const FEEDBACK: Partial<Record<Outcome, string>> = {
  recognized: SAY.saidIt,
  close: SAY.close,
  other_word: SAY.otherWord,
  too_quiet: SAY.louder,
  too_short: SAY.wholeWord,
};
export const feedback = (o: Outcome | null) => (o && FEEDBACK[o]) || SAY.notHeard;
// Model the target again even when recognition was inconclusive.
export const REPLAY: Outcome[] = ["close", "other_word", "uncertain", "no_speech", "too_short"];
export const TRIES_BEFORE_MOVING_ON = 3;

export function assessWord(getToken: GetToken, childId: string, target: Target, audio: Blob) {
  const q = new URLSearchParams({ attempt_id: crypto.randomUUID(), target: target.label });
  if (target.vocabulary_id) q.set("vocabulary_id", target.vocabulary_id);
  return api<{ outcome: Outcome }>(getToken, `/speech/practice/${childId}/attempts?${q}`, { raw: audio });
}
