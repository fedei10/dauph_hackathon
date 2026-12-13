# Fahm quality engineering

## Local checks

Use Linux, Node 22, Python 3.12, uv, Docker, GNU Make and ffmpeg. Docker must
publish ports on the local host. Install frontend dependencies and the matching
Chromium headless shell once from the repository root.

```sh
npm --prefix frontend ci
(cd frontend && npx playwright install --with-deps chromium --only-shell)
make quality
```

The build uses the existing Google font and vision model downloads. Keep ports
3310 and 8310 free. The runner installs locked backend dependencies, creates a
PostgreSQL 17 container on an ephemeral loopback port, runs migrations and
pytest, compares generated API types, runs ESLint, TypeScript and a normal
Next production build, then starts synthetic web and API servers for Playwright.
The exit trap stops only the newly created container. Never use an existing DB
for this suite. The tests roll migrations back and truncate tables.

| Command | Purpose |
| --- | --- |
| `bash quality/check.sh backend` | Pytest including Schemathesis, database and graph checks, plus schema drift |
| `bash quality/check.sh frontend` | Lint, typecheck and build |
| `bash quality/check.sh browser` | Playwright with disposable PostgreSQL after frontend assets have been built |
| `npm --prefix frontend run api:types` | Refresh `frontend/lib/generated.ts` after a reviewed FastAPI schema change |
| `cd frontend && npx playwright show-report` | Inspect the last synthetic run |
| `cd frontend && npx playwright show-trace test-results/<failure>/trace.zip` | Inspect network and DOM evidence |

The three GitHub Actions jobs use the same runner. Only synthetic browser
failures upload traces, screenshots, videos and network/console attachments.
Artifacts expire after five days. Use the recorded W3C trace ID for correlation.
Normal pytest disables remote telemetry. Run
`FAHM_QA_TRACE=1 bash quality/check.sh browser` to export redacted synthetic
API traffic to loopback LGTM, then inspect Tempo and Loki as
described in AGENTS.md. A GraphInterrupt at the approval node can be an
expected checkpoint. Verify the persisted run state before treating it as a fault.

## Boundaries

The separate browser build copies app sources into a temporary sibling directory,
omits local environment files and the Clerk proxy, and aliases the Clerk React
module there only. It exercises production-mode rendering and service workers.
The normal build retains real Clerk. Each test creates a fresh synthetic child,
installs a local profile and enters the caregiver PIN through the UI.
The loopback fixture swaps a non-secret marker for a short-lived locally signed
JWT. FastAPI uses the Clerk SDK, child grants, actual PostgreSQL transactions,
Alembic schema, LangGraph worker, interrupts and PostgreSQL checkpoints.

Only model generation, speech recognition, the model judge and synthesis are
simulated. Browser capture uses Chromium's synthetic device and MediaRecorder.
The server converts the real upload with ffmpeg. No family recordings are
fixtures. Tests check visibility before approval, publication, child interactions,
revisions, rejection, pronunciation feedback and caregiver review. Offline tests
use a separate worker-enabled project and wait for the cache to populate.

Schemathesis generates positive and negative examples for child pagination,
planning, approval, revision and review. Explicit checks cover malformed bodies,
missing or invalid auth and populated speech responses. The suite validates
HTTP status and the OpenAPI response body. The frontend checks its JSON envelope,
goal and publication shapes and speech results at runtime. Generated types are
checked independently. Changes to one contract must be reviewed against both.

## Optional live checks

The live tests are separate from CI and can incur provider charges. Use an
isolated Clerk development instance with a synthetic user
`fahm+clerk_test@example.com`. Supply `FAHM_CLERK_TEST_PUBLISHABLE_KEY` and
`FAHM_CLERK_TEST_SECRET_KEY` through a secret manager, then run
`npm --prefix frontend run e2e:clerk`. This session-only smoke test uses
[Clerk's Playwright utilities](https://clerk.com/docs/guides/development/testing/playwright/overview)
on port 3311 with recording disabled. Never use production keys or a personal
account. Live provider checks require separate authorization and synthetic data.

From `backend/`, `uv run python -m scripts.eval_speech_judge --langsmith` runs
the live judge and uploads a synthetic LangSmith experiment. Review accuracy,
false praise and missed recognition. CI tests the evaluator functions without
sending prompts. Existing live personalization and ablation scripts also stay
outside pytest discovery. Never upload browser auth state or production logs.

## Audit of revision 2f5e707

All 146 existing backend tests passed against a fresh database. ESLint and
TypeScript passed. The first production build failed in the asset copy step
because local node_modules lacked the declared MediaPipe dependency. Installing
the locked camera dependencies restored the build. Existing coverage included
role checks, migration round trips through 0006, model routing and limits,
process restart, approval races, caregiver feedback and audio conversion.
The missing layers were integrated browser state, cross-service regression
checks, generated contract drift, malformed successful API replies, cache
upgrades and replay during permission or provider changes.

### Reproduced failures

| Reproduction | Cause and regression |
| --- | --- |
| Run the type check after a clean checkout | The absent Next route declarations made LayoutProps unknown. Generate them before running tsc. |
| Request children with page 36893488147419103232 | Offset overflowed asyncpg bigint and returned 500. Tempo `8db3b423f80f3fdc7069875c31653df7` showed SQLAlchemy DataError. The shared page bound now returns 422. |
| Post an empty speech event through generic events, then fetch summary | A missing label raised KeyError in trace `a9b551ceeaf6d9099106a9763a4affae`. Device events now exclude coach writes and reserved IDs. Invalid legacy rows produce a warning and stay out of progress. |
| Revoke access during recognition | A 404 still left a stored attempt. Recheck permissions after recognition and before insertion. |
| Replay one attempt with changed ASR output | The second response disagreed with the saved row. The unique insert winner now supplies the recorded assessment. Changing the word under one ID returns 409. |
| Interrupt a prompt with microphone capture | Chromium reported a revoked blob URL. Cancel pending audio before starting a new load and detach cancelled sources before revocation. |
| Activate a new worker alongside another cache, or reload a routine offline | Cleanup erased unrelated caches and a Next RSC prefetch missed cached HTML. Limit cleanup to Fahm and fall back to cached child documents. |
| Validate API examples against the published schema | Speech error envelopes and malformed JSON status 400 were undocumented. Integral JSON numbers such as 1.0 failed strict integer validation. Strings, booleans and fractional versions remain invalid. |
| Feed malformed successful replies into the frontend client | Type assertions accepted invalid plans, summaries and outcomes. Response validation now raises a generic ApiError without attaching the payload. |

Tempo supplied the two synthetic exception waterfalls above. Loki confirmed
both 500 responses and their exceptions using the structured metadata filter
`{service_name="kelma-api"} | trace_id="<id>"`. The earlier
agent trace `7055819f25bbfffba0594527d792cafb` contained an approval interrupt.
That observation alone does not establish a provider failure.

### Verified locally after changes

`FAHM_QA_TRACE=1 make quality` passed 180 backend tests with three dependency
warnings, API type drift checks, ESLint, TypeScript and a 35-page production
build. Playwright passed nine response checks and eight Chromium browser tests.
Goal requests preserved the browser trace ID in the API response. A synthetic
speech attempt returned 200 in Loki and took 377 ms in Tempo under trace
`f5ae550ec0d2497dab783266d63ced24`. These IDs refer to the local LGTM retention
window. They are examples for diagnosis, not performance thresholds.

### Remaining risks and limits

- Live Clerk, Azure, Groq, FreeLLMAPI and LangSmith behavior depends on separate
  accounts, quotas and service availability. The deterministic suite makes no
  live quality or latency claim. The inspected backend has an Opik trace ID
  field but no active Opik exporter was established.
- Chromium mobile emulation cannot establish real iOS microphone behavior.
  The offline tests cover a warmed routine and a worker upgrade. Interrupted
  first installs and camera model availability need additional device checks.
- Speech retries can repeat recognition work before the unique insert settles.
  The tests check durable outcomes and row counts. Provider billing and actual
  child pronunciation accuracy are outside this evidence.
