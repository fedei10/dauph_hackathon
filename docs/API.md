# Kelma API — v1 contracts

Base URL: `/api/v1`. Live, interactive docs (with request/response examples) are served by
FastAPI at `/docs` (Swagger) and `/redoc`; the raw spec is at `/openapi.json`.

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

Every response, success or error:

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

`code` always equals the HTTP status. List endpoints take `?page=` (≥1, default 1) and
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

## Data model (16 tables)

`users`, `child_profiles`, `child_access`, `pictograms`, `vocabulary`,
`communication_boards`, `board_tiles`, `communication_goals`, `learning_plans`,
`social_stories`, `social_story_pages`, `exercises`, `exercise_sessions`,
`communication_events`, `agent_runs`, `approvals`.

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

```bash
cd backend
make install                 # uv sync
make migrate                 # alembic upgrade head on the DB in .env
make seed clerk=user_xxx     # synthetic Adam + 24-tile Derja board, owned by your Clerk user
make run                     # http://localhost:8000/docs
make test-db && make test    # separate local Postgres (kelma_test on :55432)
```
