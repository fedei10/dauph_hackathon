"use client";
/** Calls to the FastAPI backend (docs/API.md). Every answer is {code, message, data}. */
import type { RemoteExercise, RemoteStory } from "./store";

export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
export type GetToken = () => Promise<string | null>;
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}
export async function api<T>(getToken: GetToken, path: string, init?: { method?: string; body?: unknown }): Promise<T> {
  const token = await getToken();
  if (!token) throw new ApiError(401, "signed out");
  let r: Response;
  try {
    r = await fetch(API + path, {
      method: init?.method ?? (init?.body ? "POST" : "GET"),
      headers: { Authorization: `Bearer ${token}`, ...(init?.body ? { "Content-Type": "application/json" } : {}) },
      body: init?.body ? JSON.stringify(init.body) : undefined,
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new ApiError(0, "offline");
  }
  if (r.ok && r.headers.get("content-type")?.startsWith("audio/")) return (await r.blob()) as T;
  const json = await r.json().catch(() => null);
  if (!r.ok) throw new ApiError(r.status, json?.message ?? r.statusText);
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
  tiles: { tile_id: string; label: string; pictogram: { slug: string } | null }[];
};
export type RunStatus = "queued" | "running" | "awaiting_approval" | "publishing" | "completed" | "rejected" | "failed";
export type Run = {
  run_id: string;
  status: RunStatus;
  error: string | null;
  draft_version: number | null;
  plan: null | {
    objective: string;
    proposed_vocabulary: { label: string; glyph: string | null; category: string; french: string }[];
    stories: RemoteStory[];
    exercises: RemoteExercise[];
    media_requirements: string[];
  };
};
