"use client";

// One handoff in this tab, never in the URL, profile, or persistent storage.
// Issued after PIN setup or from the PIN-gated parent page. Leaving/reloading the preview loses it.
type Handoff = { childId: string; sessionId: string; expires: number };
let pending: Handoff | null = null;

export function handOffCoach(childId: string, sessionId: string) {
  pending = { childId, sessionId, expires: Date.now() + 180_000 };
}

export function takeHandoff(childId: string, sessionId: string) {
  const pass = pending;
  pending = null;
  if (pass?.childId === childId && pass.sessionId === sessionId && pass.expires > Date.now()) return pass;
  return null;
}
