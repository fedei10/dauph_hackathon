"use client";
import { api, type ChildRead, type GetToken, type Page, type Snapshot } from "./api";
import { getApp, update, type Child, type RoundProgress, type RemoteExercise, type RemoteStory } from "./store";
import type { Round } from "./game";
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
  for (const progress of getApp().pendingRounds) {
    await sendRound(getToken, progress);
  }
  await loadBoard(getToken);
  await sendEvents(getToken);
  await loadContent(getToken);
}

export async function loadBoard(getToken: GetToken) {
  const { childId } = getApp().remote!;
  const boards: Snapshot[] = [];
  for (let page = 1; ; page++) {
    const result = await api<Page<{ id: string }>>(getToken, `/children/${childId}/boards?page=${page}&page_size=50`);
    for (const board of result.items) {
      boards.push(await api<Snapshot>(getToken, `/boards/${board.id}/snapshot`));
    }
    if (!result.items.length || boards.length >= result.pagination.total) break;
  }
  if (getApp().remote?.childId !== childId) return;
  const ours = Object.fromEntries(Object.entries(SERVER_SLUG).map(([a, b]) => [b, a]));
  const tiles: Record<string, string> = {};
  for (const board of boards) for (const t of board.tiles) {
    tiles[t.tile_id] = t.tile_id;
    if (t.pictogram) tiles[ours[t.pictogram.slug] ?? t.pictogram.slug] = t.tile_id;
  }
  update({ remote: { childId, boardId: boards[0]?.board_id ?? null, tiles, boards } });
}

/** Each pick includes its predecessors so reconnects can send only the newest state. */
export function recordPick(round: Round, picked: string[], getToken: GetToken, userId?: string | null) {
  const { remote, ownerId } = getApp();
  if (!remote || !ownerId || (userId && userId !== ownerId)) return;
  const index = (id: string) => round.choices.findIndex((c) => c.id === id);
  const progress: RoundProgress = {
    childId: remote.childId,
    session_id: round.sessionId,
    exercise_id: round.exercise?.id ?? null,
    correct_index: index(round.target.id),
    choice_count: round.choices.length,
    picks: picked.map(index),
  };
  update((s) => ({ pendingRounds: [...s.pendingRounds.filter((p) => p.session_id !== progress.session_id), progress] }));
  if (userId === ownerId && navigator.onLine) void sendRound(getToken, progress);
}

async function sendRound(getToken: GetToken, { childId, ...body }: RoundProgress) {
  if (getApp().remote?.childId !== childId) return;
  try {
    await api(getToken, `/children/${childId}/exercise-sessions`, { body });
  } catch {
    // Keep the latest picks for the normal background sync.
    return;
  }
  update((s) => ({
    pendingRounds: s.pendingRounds.filter((p) => p.session_id !== body.session_id || p.picks.length > body.picks.length),
  }));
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
  if (getApp().remote?.childId !== childId) return;
  update({ stories: stories.items, exercises: exercises.items });
}

export async function pushProfile(getToken: GetToken) {
  const { child, remote } = getApp();
  if (!child || !remote) return;
  await api(getToken, `/children/${remote.childId}`, { method: "PATCH", body: profileForServer(child) }).catch(() => undefined);
}
