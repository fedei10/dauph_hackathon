"use client";
/** Calls to the FastAPI backend (docs/API.md). Every answer is {code, message, data}. */
import type { RemoteExercise, RemoteStory } from "./store";
import { newTraceparent, reportApiError, setLastTraceparent } from "./telemetry-client";

export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
export type GetToken = () => Promise<string | null>;
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}
/** `raw` sends a Blob as the request body with its own type (e.g. a WAV recording). */
export async function api<T>(getToken: GetToken, path: string, init?: { method?: string; body?: unknown; raw?: Blob }): Promise<T> {
  const token = await getToken();
  if (!token) throw new ApiError(401, "signed out");
  const traceparent = newTraceparent();
  setLastTraceparent(traceparent);
  let r: Response;
  try {
    r = await fetch(API + path, {
      method: init?.method ?? (init?.body || init?.raw ? "POST" : "GET"),
      headers: {
        Authorization: `Bearer ${token}`,
        traceparent,
        ...(init?.raw ? { "Content-Type": init.raw.type } : init?.body ? { "Content-Type": "application/json" } : {}),
      },
      body: init?.raw ?? (init?.body ? JSON.stringify(init.body) : undefined),
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new ApiError(0, "offline");
  }
  if (r.ok && /^(audio|image)\//.test(r.headers.get("content-type") ?? "")) return (await r.blob()) as T;
  const json = await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status >= 500) reportApiError({ path, status: r.status, message: json?.message ?? r.statusText });
    throw new ApiError(r.status, json?.message ?? r.statusText);
  }
  return json.data as T;
}

export type Page<T> = { items: T[]; pagination: { total: number } };
export type ChildRead = {
  id: string;
  display_name: string;
  birth_year: number | null;
  communication_level: string | null;
  preferences: Record<string, unknown>;
  role: string;
};
export type Snapshot = {
  board_id: string;
  tiles: { tile_id: string; position: number; is_hidden: boolean; label: string; vocabulary_id: string;
    pictogram: { id: string; slug: string; image_path: string | null; glyph: string | null } | null }[];
};
export type RunStatus = "queued" | "running" | "awaiting_approval" | "publishing" | "completed" | "rejected" | "failed";
export type Run = {
  run_id: string;
  status: RunStatus;
  error: string | null;
  draft_version: number | null;
  needs_revision?: boolean;
  media_blocker?: "disabled" | "zero_limit" | null;
  plan: null | {
    objective: string;
    reused_vocabulary: { label: string; glyph: string | null; pictogram_id?: string | null; image_path?: string | null }[];
    proposed_vocabulary: { label: string; glyph: string | null; category: string; french: string; pictogram_id?: string | null; image_path?: string | null }[];
    stories: RemoteStory[];
    exercises: RemoteExercise[];
    media_requirements: string[];
  };
};
