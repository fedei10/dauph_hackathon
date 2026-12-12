"use client";
import { api, type ChildRead, type GetToken, type Page, type Snapshot } from "./api";
import { getApp, update, type Child, type RemoteExercise, type RemoteStory } from "./store";
import { SERVER_SLUG } from "./words";

/** The only part of the profile that is sent. Health answers are left out on purpose. */
export function profileForServer(c: Child) {
  return {
    display_name: c.name,
    birth_year: c.birthYear,
    primary_language: "aeb",
    communication_level: c.speech,
    preferences: {
      grid: c.grid,
      voice: c.voice === "hedi" ? "ar-TN-HediNeural" : "ar-TN-ReemNeural",
      gender: c.gender,
      tutor: { min_choices: 2, max_choices: 4 },
    },
  };
}

let running: Promise<void> | null = null;
/** Sends what is new and fetches approved content. Safe to call often; does nothing when signed out or offline. */
export function sync(getToken: GetToken): Promise<void> {
  running ??= run(getToken)
    .catch(() => undefined)
    .finally(() => (running = null));
  return running;
}

async function run(getToken: GetToken) {
  const { child, remote } = getApp();
  if (!child) return;
  if (!remote) {
    const made = await api<ChildRead>(getToken, "/children", { body: profileForServer(child) });
    update({ remote: { childId: made.id, boardId: null, tiles: {} } });
  }
  if (!getApp().remote!.boardId) await loadBoard(getToken);
  await sendEvents(getToken);
  await loadContent(getToken);
}

async function loadBoard(getToken: GetToken) {
  const { childId } = getApp().remote!;
  const boards = await api<Page<{ id: string; is_default: boolean }>>(getToken, `/children/${childId}/boards`);
  const board = boards.items[0];
  if (!board) return;
  const snap = await api<Snapshot>(getToken, `/boards/${board.id}/snapshot`);
  const ours = Object.fromEntries(Object.entries(SERVER_SLUG).map(([a, b]) => [b, a]));
  const tiles: Record<string, string> = {};
  for (const t of snap.tiles) if (t.pictogram) tiles[ours[t.pictogram.slug] ?? t.pictogram.slug] = t.tile_id;
  update({ remote: { childId, boardId: board.id, tiles } });
}

async function sendEvents(getToken: GetToken) {
  const remote = getApp().remote!;
  const waiting = getApp().events.filter((e) => !e.synced).slice(0, 500);
  if (!waiting.length) return;
  await api(getToken, "/events/batch", {
    body: {
      events: waiting.map((e) => ({
        client_event_id: e.id,
        child_id: remote.childId,
        event_type: e.type,
        occurred_at: e.at,
        ...(e.word && remote.tiles[e.word] ? { tile_id: remote.tiles[e.word] } : remote.boardId ? { board_id: remote.boardId } : {}),
        payload: e.text ? { text: e.text } : {},
      })),
    },
  });
  const sent = new Set(waiting.map((e) => e.id));
  update((s) => ({ events: s.events.map((e) => (sent.has(e.id) ? { ...e, synced: true } : e)) }));
}

export async function loadContent(getToken: GetToken) {
  const { childId } = getApp().remote!;
  const [stories, exercises] = await Promise.all([
    api<Page<RemoteStory>>(getToken, `/children/${childId}/stories`),
    api<Page<RemoteExercise>>(getToken, `/children/${childId}/exercises`),
  ]);
  update({ stories: stories.items, exercises: exercises.items });
}

export async function pushProfile(getToken: GetToken) {
  const { child, remote } = getApp();
  if (!child || !remote) return;
  await api(getToken, `/children/${remote.childId}`, { method: "PATCH", body: profileForServer(child) }).catch(() => undefined);
}
