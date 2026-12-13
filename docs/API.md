# Kelma API — v1 contracts

Base URL: `/api/v1`. Live, interactive docs (with request/response examples) are served by
FastAPI at `/docs` (Swagger) and `/redoc`; the raw spec is at `/openapi.json`.

## Caregiver memory review

Only an owner or caregiver with current access can use these child-scoped endpoints.
The normal response envelope wraps the following data.

* `GET /api/v1/children/{child_id}/memories` returns pending and approved preferences, newest first.
  Each has `id`, `source_run_id`, `topic`, `aspect`, `value` and `status`.
* `POST /api/v1/children/{child_id}/memories/{memory_id}/review` accepts
  `{"action":"approve"}` or `{"action":"reject"}` on a pending item.
  Use `{"action":"revoke"}` on an approved item. A successful response contains the
  updated item. A stale decision returns 409. Unknown or cross-child IDs return 404.

Approving a plan never approves a preference. After publication, extraction can finish
later or produce no proposals. Approving a replacement revokes the previous value
for that child, topic and aspect in the same transaction. Review remains available
when extraction and recall are disabled. A draft's `memory_cache_hits` counts reused
topic classifications. See [memory setup and limitations](MEMORY.md).

## Authentication

Clerk is the only identity provider. Send the Clerk **session token** on every request:

```
Authorization: Bearer <token>        // frontend: const token = await getToken()
```

The backend verifies it with Clerk's official Python SDK (`clerk-backend-api`): signature,
expiry, and the `azp` claim against `CLERK_AUTHORIZED_PARTIES`. The local `users` row is
created on the first authenticated call and only stores the Clerk user id (`sub`), never
credentials. Missing/invalid/expired token → `401` with `WWW-Authenticate: Bearer`.

## Response envelope

JSON responses use the following envelope (health and binary media are exceptions).

```json
{ "code": 200, "message": "OK", "data": { ... } }
```

Lists put items and pagination inside `data`:

```json
{
  "code": 200,
  "message": "OK",
  "data": {
    "items": [ ... ],
    "pagination": { "page": 1, "page_size": 20, "total": 3, "total_pages": 1 }
  }
}
```

`code` always equals the HTTP status. List endpoints take `?page=` (1–92233720368547759, default 1) and
`?page_size=` (1–100, default 20).

| Status | When |
|---|---|
| 401 | No/invalid Clerk session token |
| 403 | You have access to the child, but your role does not allow the action |
| 404 | Resource does not exist **or you have no access to it** (no existence leak) |
| 409 | Conflicts with existing data (e.g. unique constraint) |
| 422 | Validation failed; `data` lists the errors (or `{"index": n}` for batch events) |

## Roles (per child)

Access is granted per child in `child_access`. The creator of a child is its `owner`.

| Role | Read child & boards | Edit child | Record events |
|---|:-:|:-:|:-:|
| owner | ✓ | ✓ | ✓ |
| caregiver | ✓ | ✓ | ✓ |
| therapist | ✓ | – | ✓ |
| viewer | ✓ | – | – |

---

## Endpoints

### `GET /auth/me`
Current user (provisioned on first call) and the children they can access.

```json
{
  "code": 200, "message": "OK",
  "data": {
    "user": { "id": "0b6f…", "clerk_user_id": "user_2abc…", "email": null,
              "display_name": null, "created_at": "2026-12-12T10:00:00Z" },
    "children": [ { "child_id": "5a1c…", "display_name": "Adam", "role": "owner" } ]
  }
}
```

### `POST /children` → `201`
Creates the profile, makes the caller `owner`, and creates a default **starter board**
(4×6) filled with the shared default vocabulary. Unknown fields are rejected.

```json
{ "display_name": "Adam", "birth_year": 2019, "primary_language": "aeb",
  "communication_level": "emerging", "preferences": { "grid": "4x6" } }
```

Only `display_name` (1–80 chars) is required. `primary_language` defaults to `aeb`
(Tunisian Arabic, ISO 639-3). Store a birth *year*, not a birthdate.

Response `data` (`ChildRead`):

```json
{ "id": "5a1c…", "display_name": "Adam", "birth_year": 2019, "primary_language": "aeb",
  "communication_level": "emerging", "preferences": { "grid": "4x6" }, "notes": null,
  "role": "owner", "created_at": "…Z", "updated_at": "…Z" }
```

`role` is the caller's role on this child.

### `GET /children`
Paginated list of children the caller can access (`ChildRead` items).

### `GET /children/{child_id}`
One `ChildRead`. `404` if it doesn't exist or you have no access.

### `PATCH /children/{child_id}`
Partial update; only fields present change. Requires `owner` or `caregiver`.
`display_name`, `primary_language` and `preferences` cannot be set to `null`.

```json
{ "communication_level": "developing" }
```

### `GET /children/{child_id}/boards`
Paginated `BoardSummary` list, default board first.

```json
{ "id": "3c2b…", "child_id": "5a1c…", "name": "Adam — Derja starter board",
  "description": "24 core Tunisian Derja words", "language": "aeb",
  "grid_rows": 4, "grid_cols": 6, "version": 1, "is_default": true,
  "created_at": "…Z", "updated_at": "…Z" }
```

### `GET /boards/{board_id}`
`BoardSummary` + live `tiles`, ordered by `position`:

```json
{ "id": "aa11…", "position": 0, "row": 0, "col": 0, "vocabulary_id": "0f1e…",
  "label_override": null, "background_color": null, "is_hidden": false }
```

`row = position // grid_cols`, `col = position % grid_cols`.

**Stable positions.** A tile's `position` is assigned once and never changed by the
system. Removing a tile leaves an empty slot (a gap in `position`s); adding a tile takes the
first free slot or an explicitly requested free one; requesting a taken slot is a `409`.
Nothing is compacted or reflowed. `version` increments on every tile change.

### `GET /boards/{board_id}/snapshot`
Everything a device needs to render the board offline. Cache it keyed on `version`.

```json
{
  "board_id": "3c2b…", "child_id": "5a1c…", "name": "Adam — Derja starter board",
  "language": "aeb", "grid_rows": 4, "grid_cols": 6, "version": 1,
  "generated_at": "2026-12-12T10:05:00Z",
  "tiles": [{
    "tile_id": "aa11…", "position": 0, "row": 0, "col": 0,
    "label": "نحب", "vocabulary_id": "0f1e…", "text": "نحب",
    "transliteration": "n7eb", "gloss_en": "I want", "category": "core",
    "background_color": null, "is_hidden": false,
    "pictogram": { "id": "9f8e…", "slug": "want", "glyph": "🙋", "image_path": null,
                   "alt_text": "Placeholder symbol for 'I want'",
                   "source": "kelma-placeholder",
                   "license": "Placeholder: Unicode emoji rendered by the device font. Not from a licensed AAC symbol set; replace before production use." }
  }]
}
```

`label` is `label_override` if set, else the vocabulary text. Hidden tiles are included
(`is_hidden: true`) so the layout is preserved; the client decides how to render them.

### `GET /pictograms/search?q=water[&language=en]`
Paginated `PictogramRead` list. Case-insensitive match on label/slug, or exact keyword
match; exact label matches first. `%` and `_` in `q` are matched literally.

```json
{ "id": "9f8e…", "slug": "water", "label": "water", "language": "en", "glyph": "💧",
  "image_path": null, "alt_text": "Placeholder symbol for 'water'",
  "keywords": ["water", "drink", "thirsty"],
  "source": "kelma-placeholder", "license": "Placeholder: … Not from a licensed AAC symbol set …" }
```

### `POST /events` → `201` (new) or `200` (duplicate)
Records one communication event. Requires `owner`, `caregiver` or `therapist`.

```json
{
  "client_event_id": "a3f1c9e2-7b4d-4e8a-9c1f-2d3e4f5a6b7c",
  "child_id": "5a1c…",
  "event_type": "tile_tap",
  "occurred_at": "2026-12-12T09:15:00Z",
  "tile_id": "aa11…",
  "device_id": "tablet-livingroom",
  "payload": {}
}
```

- `event_type`: `tile_tap` | `sentence_spoken` | `sentence_cleared` | `board_opened` | `board_closed`.
- Device events cannot use the `speech:` or `speech-review:` prefixes for `client_event_id`.
  Use the speech practice endpoints for assessments and reviews.
- `occurred_at` must carry a timezone offset; it is stored in UTC.
- If `tile_id` is given, `board_id` and `vocabulary_id` are filled from the tile (if you
  also send them, they must match).
- `board_id` must belong to `child_id`; `vocabulary_id` must be shared or that child's own.

**Deduplication.** The device generates `client_event_id` once and reuses it on every
retry. `(child_id, client_event_id)` is unique in the database; a repeat returns `200` with
the original event's id:

```json
{ "code": 200, "message": "Event already recorded",
  "data": { "id": "1111…", "client_event_id": "a3f1…", "duplicate": true } }
```

### `POST /events/batch` → `200`
Up to 500 events (offline sync). Validation is all-or-nothing: one unauthorized or
inconsistent event rejects the whole batch with `422`, `data: {"index": n}`, and nothing is
stored. Duplicates (already stored, or repeated inside the batch) are not errors:

```json
{ "code": 200, "message": "1 recorded, 1 duplicates",
  "data": { "accepted": 1, "duplicates": 1, "results": [
    { "id": "1111…", "client_event_id": "a3f1…", "duplicate": true },
    { "id": "9999…", "client_event_id": "b4e2…", "duplicate": false } ] } }
```

`results` is in request order.

### `GET /health`
Not enveloped: `{"status": "ok", "postgres": {"connected": true, "version": "PostgreSQL …"}}`,
or `503` with `connected: false`.

---

## Personalization

See the [engine handoff](AI_ENGINE.md) for local demo commands, the file map and evaluation.

Only owners and caregivers can start, review or decide a run. All readers with a live
child grant can retrieve published content and use speech. The API does not accept
an actor ID, a checkpoint thread ID, a tool list or a model override from the client.

| Method and route under /api/v1 | Input | Successful data |
| --- | --- | --- |
| POST /agents/plan | `{"child_id":"<uuid>","goal":"Ask for water"}` | 202 Run |
| GET /agents/runs/{run_id} | UUID path | 200 Run |
| POST /agents/runs/{run_id}/approve | Decision | 202 Run |
| POST /agents/runs/{run_id}/reject | Decision | 202 Run |
| POST /agents/runs/{run_id}/revise | Decision with feedback | 202 Run |
| POST /agents/runs/{run_id}/complete-media | Decision | 202 Run, or 409 if unavailable |
| GET /children/{child_id}/stories | pagination | 200 Page of Story |
| GET /children/{child_id}/exercises | pagination | 200 Page of Exercise |
| POST /speech/generate | `{"child_id":"<uuid>","text":"نحب ماء","voice":"ar-TN-ReemNeural"}` | 200 `{"audio_id":"<uuid>"}` |
| GET /speech/voices | none | 200 array of voice names |
| GET /speech/{audio_id} | UUID path | 200 private audio/mpeg bytes |
| GET /speech/practice/{child_id} | UUID path | 200 array of PracticeTarget |
| POST /speech/practice/{child_id}/attempts | query `attempt_id`, `target`, optional `vocabulary_id`; body: the browser recording as `audio/*` (WebM/Opus, Ogg, MP4/AAC, WAV or MP3, max 1 MB; ffmpeg converts it to 16 kHz mono PCM, needs `ffmpeg` on the server) | 200 PracticeResult, 409 conflicting attempt ID, 422 unreadable audio, 503 ffmpeg or Azure unavailable |
| GET /speech/practice/{child_id}/summary | UUID path | 200 PracticeSummary: per-word progress (`box`, `due`, outcome counts, caregiver confirmations) + `coach_agreement` |
| GET /speech/practice/{child_id}/review | UUID path | 200 up to 10 ReviewItem (attempts from the last 14 days a caregiver can confirm, with `heard`) |
| POST /speech/practice/{child_id}/review/{attempt_id} | body `{said_it: bool}` | 200 ReviewResult; 404 unknown attempt |

**Speech practice** (`/child/speech-practice`). PracticeTarget is `label`, `vocabulary_id`,
`pictogram_id`, `image_path`, `glyph`, `audio_id` (approved reference audio), `difficulty`
(`word`/`phrase`), `from_goal`, `attempts`, `recognized`. Targets come from approved goals
first, then the default board; single words before phrases; least practised first. Any
reader may list targets; owner, caregiver or therapist may submit attempts.
PracticeResult is `attempt_id`, `outcome`, `judge`, `quality` (`seconds`, `peak_db`,
`clipped`) and `next` (the suggested next target or null). `outcome` is `recognized`,
`close`, `other_word` (the recogniser's alternatives agree on one clear different word — a rule, not the LLM; the child hears the target again, never what was heard), `uncertain`, `no_speech`, `too_quiet` or `too_short`. Pipeline: audio-quality
checks, Azure STT (ar-TN), exact target-word match after Arabic spelling normalisation
(`judge: "rules"`); when that is unsure, an LLM judge (`judge: "ai"`, node `speech` in
`LLM_NODE_MODELS`, traced in LangSmith as `speech_judge`) weighs the recogniser's
alternatives against the target for Derja spellings and one misheard sound. The judge sees
only the target word, the recognised text and duration/loudness — never audio or child
identifiers — and falls back to the rules if the provider fails. It says whether the word was heard, **not** how well it was
pronounced: Azure pronunciation assessment does not support ar-TN and ASR is unreliable on
children with speech difficulties, so never show it as a score. Audio exists only in a temp file during
conversion. The speech event stores the normalized top recognition result (up to 80 characters)
for caregiver review. The response to the child omits that text. The database records one
assessment per child and `attempt_id`. A successful retry returns the stored assessment and
a current suggestion. Reusing the ID for a different target or vocabulary ID returns 409.
Azure unavailability returns 503.

**Coach learning loop.** Caregivers answer "did the child say it?" for unsure attempts
(`speech_review` events, append-only, latest wins). A "yes" (1) overrides the coach in
progress counts, (2) makes that recognised form an accepted pronunciation for this child
(`judge: "caregiver"` on later attempts, no LLM call), and (3) labels the coach for
`coach_agreement` (false rejections / acceptances). The recogniser's top guess is stored with
each attempt (`payload.heard`) for this review only: shown to caregivers, never to the child,
never logged. Word order uses spaced repetition (Leitner boxes 0-4, back after 0/1/2/4/8 days;
a miss resets to 0; quality failures don't count). The personalization agent reads the same
progress through the `get_speech_practice_summary` tool (counts only, no recogniser text) and
prefers easier messages for words that stay "close" or "other_word". Evaluate the decision
step with `python -m scripts.eval_speech_judge [--langsmith]` (synthetic cases only). Try the pipeline with your own voice: `python -m scripts.practice_mic ماء` (ffmpeg microphone capture, or `--file`).

Goal length is 1–1000. A Decision is `{"draft_version":1,"feedback":"Use two pages"}`.
Use the exact positive integer from review. Feedback is optional except for revisions
(1–1000 characters). A new POST creates a separate goal. Poll the returned ID instead
of resubmitting a goal. Decision conflicts and unresolved media return 409. Request
completion for the same draft version if the plan has unresolved symbols and
`media_blocker` is null. When the field is `disabled` or `zero_limit`, explain the
setting and offer revision or rejection. Speech accepts up to 2000 characters and an
optional voice from /speech/voices. Azure unavailability returns 503. Try the pipeline with your own voice: `python -m scripts.practice_mic ماء` (ffmpeg microphone capture, or `--file`). Send bearer auth
on audio downloads too. Never expose the media directory as static files.

Run fields are `run_id`, `status`, nullable `error`, `draft_id`, `draft_version`,
`approval_id`, and `plan`. IDs are UUIDs. Poll while queued, running or publishing.
Show the review only at awaiting_approval. When `needs_revision` is true the model
returned a refusal as a draft. Offer revision of the original goal or rejection.
Approval and image completion return 409 until a valid revision replaces the draft. Stop on rejected, completed or failed.
On validation exhaustion the run also carries repair_attempts and issues with resource
and message. The approved plan supplies the rendering snapshot for active child resources.

- Plan includes objective, decision_summary, board_version, reused_vocabulary,
  proposed_vocabulary, stories, exercises and media_requirements (unresolved labels).
- Entries include label, spoken, pictogram_id, source, glyph, image_path, audio_required,
  audio_id and vocabulary id when stored. Proposals add arabic, french, english, category,
  reason, symbol, board_id, new_board and zero-based position. The symbol is a search term.
- Story includes id, title and ordered pages. Each page includes page_number (from 1),
  text, narration, word, vocabulary_id, label, pictogram_id, source, image_path, glyph and audio_id.
- Exercise includes id, exercise_type (picture_matching), instruction, target_word,
  choices, correct_choice_index (from 0), hint_after_attempts, show_answer_after_attempts
  and audio_id. Choice fields are label, vocabulary_id, pictogram_id, source, image_path
  and glyph. Compare the selected index locally. Render an optional hint after one
  miss and offer the answer after two. Never send a child's selections to the LLM.
- Before publication audio and new vocabulary IDs are absent or null. Unresolved
  symbols can have a null pictogram_id. Image paths refer to the team's local catalog.
  Fetch verified artwork with authenticated GET /pictograms/{pictogram_id}/image.
  SVG, PNG, JPEG and WebP files up to 5 MB are supported. The route returns 404
  for placeholders, missing or modified files and unverified redistribution terms.

### Related features

Use `"kind":"routine"` alongside child_id and goal on POST /agents/plan to request
an ordered visual routine. Approved routines appear in stories with kind routine.
The default kind practice generates stories with kind story and/or matching exercises.

| Route | Contract |
| --- | --- |
| GET /children/{child_id}/activity-report | Owner/caregiver only. Returns counts by event type, summary and optional next_goal. The configured LLM can select a focus and an available word. The server computes and renders the numbers. |
| POST /children/{child_id}/suggestions | Any reader. Accepts sentence (up to 500 chars) and context (up to 120), both optional strings. Returns up to three visible board choices with label and vocabulary_id. No automatic speech, insertion or tile changes. |
| POST /children/{child_id}/exercise-sessions | Owner, caregiver or therapist. Send cumulative round progress. Returns 200 with true, including duplicate or stale prefixes. |
| GET /children/{child_id}/tutor | Owner/caregiver only. Returns attempts, completed, hints and nullable proposed_choices for up to 30 recent sessions. Set child preferences.tutor to {"min_choices":2,"max_choices":4} for proposals. Hints come from integer result.hints, completion from ended_at. Nothing is applied automatically. |

Send a fresh session UUID for each round. For example, a miss then success on
a built-in question sends `{"session_id":"<uuid>","exercise_id":null,"choice_count":2,"correct_index":1,"picks":[0,1]}`.
For published rounds use the approved exercise UUID and original choice positions.
The server checks the child and approved answer, rejects conflicting histories with
409 and counts a round as complete only when the final pick is correct. The tutor
uses aggregate history. Individual picks stay out of model prompts.

These are activity summaries and practice proposals. They do not establish ability or clinical improvement.

### Browser example

Pass Clerk's getToken function, fetch a new token on each poll and download speech as a blob.

```ts
async function kelma(getToken: () => Promise<string | null>, path: string, body?: object) {
  const token = await getToken()
  if (!token) throw new Error("Sign in first")
  const r = await fetch("http://localhost:8000/api/v1" + path, {
    method: body ? "POST" : "GET",
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined
  })
  if (r.ok && r.headers.get("content-type")?.startsWith("audio/")) return r.blob()
  const result = await r.json()
  if (!r.ok) throw new Error(result.message)
  return result.data
}

const { children } = await kelma(getToken, "/auth/me")
const child_id = children[0].child_id // use the caregiver's selection
const run = await kelma(getToken, "/agents/plan", {
  child_id, goal: "Help Adam ask his teacher for help when he doesn't understand an exercise."
})
const path = "/agents/runs/" + run.run_id
const review = await kelma(getToken, path) // poll every 1–2 seconds until review
// Attach this handler to the adult's explicit approval button only.
const approve = () => kelma(getToken, path + "/approve", { draft_version: review.draft_version })
// Once polling returns completed
const stories = await kelma(getToken, "/children/" + child_id + "/stories")
const exercises = await kelma(getToken, "/children/" + child_id + "/exercises")
// Ordinary Speak uses no graph.
const clip = await kelma(getToken, "/speech/generate", { child_id, text: "نحب ماء" })
const blob = await kelma(getToken, "/speech/" + clip.audio_id)
```

## Data model (17 application tables)

`users`, `child_profiles`, `child_access`, `pictograms`, `vocabulary`,
`communication_boards`, `board_tiles`, `communication_goals`, `learning_plans`,
`social_stories`, `social_story_pages`, `exercises`, `exercise_sessions`,
`communication_events`, `agent_runs`, `approvals`, `audio_assets`.

- UUID primary keys (`gen_random_uuid()`), `timestamptz` timestamps; DB sessions run in UTC.
- Soft delete (`deleted_at`) on user-editable entities; `communication_events` is append-only.
- `is_default` / `can_delete` on boards, vocabulary and pictograms: seeded rows are
  protected from deletion.
- JSONB: child `preferences`, goal `success_criteria`, learning `plan`, exercise `config`,
  session `result`, event `payload`, agent run `input` / `output`.
- Key constraints: one live default board per child; one live tile per board position and
  per vocabulary item; vocabulary text unique per (child, language), with shared items
  (`child_id` NULL) also unique (`NULLS NOT DISTINCT`, Postgres 15+); one pending approval
  per subject; `(child_id, client_event_id)` unique for events.

## Running locally

Configure backend/.env from .env.example. Use a direct or session PostgreSQL connection
with schema creation privileges. Do not use a transaction pooler. On startup the app
initializes LangGraph's private kelma_graph schema separately from Alembic. Checkpoints
contain personal data. Restrict database access, backups and retention accordingly.
Keep a persistent MEDIA_ROOT on the API host. Synthetic demo only: set
`ALLOW_DEMO_SYMBOLS=true` to render seeded Unicode symbols. The default blocks them.
Production needs verified files. Groq uses the configured model ID. LangSmith receives
filtered workflow diagnostics when configured. Use the run UUID as the LangSmith thread ID.
The configured inference provider processes
goals, vocabulary, communication preferences and activity summaries. Azure receives text
to speak. See [gateway setup](AI_ENGINE.md#inference-routing) before enabling FreeLLMAPI
or hybrid routing. Use synthetic profiles only for the gateway demo.

Each FastAPI process runs one consumer. The database holds the queue, decisions and
thread IDs. A transaction advisory lock serializes workers per run. On restart a consumer
picks up queued, running and publishing jobs from the last durable checkpoint. An external
call interrupted before checkpointing may repeat. Review survives restart. Failed runs
require a new submission. Keep the API running while polling. Use a single host for audio.

For a custom catalog, put files under MEDIA_ROOT/pictograms and pass a JSON array to
`uv run python -m scripts.import_symbols symbols.json`. Review creator, ownership and
redistribution rights manually. Repeat with `--verified` only after review and with
license terms populated. Use a fresh external_id for changed artwork. Unverified
records cannot satisfy publication. Example manifest entry:

```json
{"external_id":"help_001","label_derja":"عاوني","label_ar":"مساعدة","label_fr":"aide-moi",
 "label_en":"help me","keywords":["help","assistance","عاون"],"category":"action",
 "image_path":"pictograms/help_001.svg","creator":"Kelma team","license":null}
```

```bash
cd backend
make install                 # uv sync
make migrate                 # alembic upgrade head on the DB in .env
make seed clerk=user_xxx     # synthetic Adam + 24-tile Derja board, owned by your Clerk user
make run                     # http://localhost:8000/docs
make test-db                 # separate local Postgres (kelma_test on :55432)
make test                    # resets the test schema
uv run python -m scripts.starter_audio  # optional Azure starter cache
uv run python -m scripts.smoke_ai       # live Groq and optional LangSmith
uv run pytest -qs tests/live_personalization.py  # synthetic only, resets local test DB
```
