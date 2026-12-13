# Kelma personalization handoff

See [reviewed preferences and controlled experiments](MEMORY.md) for the opt-in LangMem
path, local embedding setup, A–E results, optimizer commands and quota limits.

The [API contracts and browser example](API.md#personalization) describe review, publication,
audio playback and related supports. See [local startup](API.md#running-locally) for configuration.

## Demo

Use a synthetic account and profile. For a disposable local demo with valid Clerk,
Groq and Azure settings in backend/.env, these commands create a new database on a
separate port from the destructive test fixture. The database credentials below
are for this loopback-only demo container. Reuse an existing container with
`docker start kelma-demo-db` on later runs.

```bash
cd backend
uv sync --locked
docker run -d --name kelma-demo-db -e POSTGRES_USER=kelma -e POSTGRES_PASSWORD=kelma -e POSTGRES_DB=kelma_demo -p 127.0.0.1:55433:5432 postgres:17-alpine
docker exec kelma-demo-db pg_isready -U kelma -d kelma_demo
export POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55433 POSTGRES_USER=kelma POSTGRES_PASSWORD=kelma POSTGRES_DB=kelma_demo POSTGRES_SSLMODE=disable
export LLM_MODEL=openai/gpt-oss-120b LLM_FAST_MODEL=openai/gpt-oss-20b LLM_TEMPERATURE=0.2 ALLOW_DEMO_SYMBOLS=true
uv run alembic upgrade head
uv run python -m scripts.seed --clerk-user-id '<your Clerk user ID>'
uv run uvicorn app.main:app --reload
```

Wait for pg_isready to report accepting connections before running Alembic.
Open /docs on port 8000. Use a Clerk session token in Authorize, GET /api/v1/auth/me
and copy Adam's child_id. Submit a goal and poll. For a constrained demo, ask for
a classroom story and picture matching using the existing target عاوني. If the first
draft adds unavailable symbols, revise with the exact draft_version and that feedback.
Inspect the actual story and exercise before approving. The automated live test
scripts the adult decision on synthetic data only.

## Inference routing

The backend on the host reached the Docker gateway at `http://localhost:3001/v1`.
Its port binding is `127.0.0.1:3001`. The running image reported revision
`2ef10455e67004ab98c241b122ec4de6f28b84f5`, server package 0.2.1 and OpenAPI
document 0.4.1. Use the running image to resolve differences with the
[upstream API guide](https://github.com/tashfeenahmed/freellmapi/blob/main/docs/en/api/01-rest-api.md).
The [local OpenAPI document](http://localhost:3001/v1/openapi.json) lists the compatible
chat, responses, messages, completions, models, usage, decision, search, embedding,
image, video, speech, transcription, Gemini and Ollama routes. Kelma uses chat completions
and model discovery. The gateway's speech endpoints are unused.

Keep the gateway private. Local routing can forward input to external providers.
For this demo use only synthetic profiles and goals. Keep API keys in backend/.env
or secret environment variables. Never put them in registry files or frontend settings.
In another container localhost targets that container. Use a private, shared Docker network
and a service URL reachable on that network, then rerun discovery inside the backend.
The host's loopback binding alone does not establish container access.

### Setup and verification

Run in the repo root with backend/.env configured as in .env.example. Set
`FREELLMAPI_API_KEY` to the gateway client key. The probes send synthetic data and consume
quota. Only probe identifiers shown by the current ready catalog.

```bash
cd backend
uv sync --locked
uv run python -m scripts.smoke_gateway
uv run python -m scripts.smoke_gateway gemini-3-flash-preview gemini-3.5-flash gemini-2.5-flash
uv run python -m scripts.smoke_gateway agnes-2.5-flash
LLM_PROVIDER=groq uv run python -m scripts.smoke_ai
make test-db
uv run pytest -q
KELMA_LIVE_MODE=groq uv run pytest -qs tests/live_personalization.py
KELMA_LIVE_MODE=freellmapi FREELLMAPI_MODEL=auto uv run pytest -qs tests/live_personalization.py
KELMA_LIVE_MODE=hybrid FREELLMAPI_MODEL=auto uv run pytest -qs tests/live_personalization.py
```

Pytest resets the loopback test database. The live fixture enables restricted routing,
uses local signed Clerk-format tokens, real Azure and optional LangSmith, and simulates Groq 429
only for the hybrid test. The live script signs off on synthetic data. Never automate
approval for actual caregivers. To use the demo server, retain the database exports
in the demo section above and start **one** of these commands from backend/.

```bash
LLM_PROVIDER=groq uv run uvicorn app.main:app
LLM_PROVIDER=freellmapi FREELLMAPI_MODEL=gemini-2.5-flash uv run uvicorn app.main:app
LLM_PROVIDER=hybrid LLM_DYNAMIC_ROUTING_ENABLED=true FREELLMAPI_MODEL=auto uv run uvicorn app.main:app
```

Direct Groq uses the configured `LLM_MODEL` for each node unless overridden.
The default is `openai/gpt-oss-120b`. An explicit Groq model ID passes through unchanged.
The `fast` alias resolves to `LLM_FAST_MODEL`. Set `LLM_NODE_MODELS` and
`FREELLMAPI_NODE_MODELS` to JSON maps keyed by planner, retrieval, vocabulary,
story, exercise, routine or report. For example, `{"retrieval":"gemini-3.5-flash-lite"}`
overrides only tool selection on the gateway. Adaptive tutoring and slot, exercise,
approval and publication checks stay deterministic. The report falls back to counts
if generation is unavailable.

### Verified routes

The first discovery returned 103 ready IDs. A [later snapshot](GATEWAY_CATALOG.md)
had 88. The gateway reported 15 platforms via `GET /v1/providers`. Health and
catalog flags are hints. Neither guarantees that a particular request will succeed.
The smoke script lists `/v1/models?execution_status=ready` and records actual
`X-Routed-Via` values with passing capabilities in gitignored `gateway-registry.json`.
It rejects ambiguous upstreams. Re-probe when the catalog, endpoint or schemas change.

| Candidate | Observed route | Successful synthetic probes |
| --- | --- | --- |
| gemini-2.5-flash | google | Text, lookup, Plan, Words, Story, Match, routine, Focus |
| gemini-3-flash-preview and gemini-3.5-flash | google | Same except Focus, rate limited |
| gemini-3.6-flash | google | Text, lookup, Plan, Words and Story before a 429 |
| gemini-3.5-flash-lite | google | Text and lookup before a 502 |
| agnes-2.5-flash | agnes | Lookup, Plan, Story, Match, routine, Focus. Text and Words missed expectations |
| mistral-small-3.2-24b and qwen3.6-27b | ovh | Text only before a 429 |
| nemotron-3.5-lightning-30b-a3b | nvidia | Text only before a 502 |

Probes request strict JSON Schema and validate returned objects with Kelma's
Pydantic schemas and resource checks. Plan tests the interaction decision and word
reuse. Lookup tests the actual tool and argument. Passing confirms observed behavior
on one case. It cannot prove native constrained decoding or linguistic quality.

With dynamic routing enabled, `auto` selects the corresponding verified named chain
or falls back to an ordered list of locally verified provider pins for the node.
The unqualified auto ID is never sent. With dynamic routing off, use explicit IDs
or a verified single-route chain. An explicit ID is translated to the provider-specific
`platform:model_id` syntax supported by this image. A bare gateway ID can span
several upstreams. A Groq route is ineligible, including after direct quota exhaustion.
An unexpected or missing route header fails closed. Keep the registry private and
trusted. Revalidate membership whenever administrators edit a named chain.

For dashboard-managed chains, set a temporary `FREELLMAPI_DASHBOARD_TOKEN` in
the setup environment and run `uv run python -m scripts.gateway_profiles`.
Remove the token after setup. The setup client calls /api/models and /api/profiles,
creates only missing empty chains with eligible members and verifies membership
by reading it back. It leaves existing chains and the active selection untouched.
The names are kelma-reasoning, kelma-tools, kelma-structured, kelma-multilingual
and kelma-lightweight. The inference key cannot manage dashboard profiles.

### Failure and telemetry behavior

The execution budget covers waiting for concurrency, backoff and model calls.
Defaults are two simultaneous requests per worker, a 60-second deadline per
invocation and two extra attempts. Both managed SDK clients disable retries.
Hybrid reserves half the deadline for an alternative when one is available.
The gateway has its own upstream loop with a default 45-second time budget and
retry ceiling of 20 in this build. Kelma avoids replaying an exhausted chain.
It can switch a failed provider pin to another eligible pin, wait for a gateway
pre-dispatch cooldown, or return to direct Groq after its cooldown within budget.
HTTP 429, 500, 502, 503, 504, temporary unavailability, connection errors and timeouts
are recoverable. Authentication errors and invalid requests terminate the call.
Malformed generated JSON and invalid tools use the graph's bounded repair path.
Each step has up to `AGENT_MAX_REPAIR_ATTEMPTS` repairs, subject to the shared
`AGENT_MODEL_CALL_LIMIT`. A revision extracts explicit page and choice counts and
recognized choice labels, constrains the provider schema for that request and checks
the resulting content again before presenting it for review.
No inference retry calls a tool, saves a draft, synthesizes speech or publishes.
The worker shares cooldowns across runs in one event loop. Other processes have
separate budgets. Generation remains sequential given observed token pressure.

With the gateway offline, direct Groq works independently. In hybrid, missing
gateway configuration leaves direct retries available. Gateway-only runs can fail
and require resubmission. No alternate route silently takes over an approval.
### LangSmith diagnostics

Set `LANGSMITH_API_KEY` in `backend/.env` and restart FastAPI. The default project is
`kelma`. Use `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT` and `LANGSMITH_WORKSPACE_ID`
to select a different project, region or workspace. Set `LANGSMITH_TRACING=false`
to opt out. Keep these settings backend-only. Avoid enabling automatic raw tracing
in the shell. The graph uses an explicit filtered callback.

Search the project for the thread whose `thread_id` equals the UUID from
`POST /agents/plan`. Generation, approval and revision have separate roots.
Node metadata shows routing attempts, served model, timing, rate limits,
validation reasons, image outcomes and HTTP status when available. The callback
omits raw graph inputs, provider bodies, vocabulary, child profiles and image URLs.
Review counts on the save step before checking publication. Old Opik links below
document historical experiments only.

A missing word triggers the vocabulary step, catalog search and generation of any
remaining pictograms. A short first-person place statement preserves the place as
the target and uses two distinct story pages by default. A refusal disguised as a
plan triggers bounded repair. A previously saved refusal must be revised or rejected.

### Routing experiments on 12 December 2026

Each Opik experiment scores ten attempts on the same synthetic goals and seeded
24-word demo catalog. Times cover generation through review or failure, including
provider waits. They exclude speech and approval. The p95 is nearest rank, so for
ten cases it is the slowest attempt. Rates, available routes and prompt versions
changed between runs. These are observations under load, not a controlled speedup.

| Route | Review / valid match | Resolved media | Story when expected | Mean / median / p95 s | 429s | Wait s | Input + output tokens |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Historical 120B | 9 / 9 | 5 | 6 total, expectation not scored | 46.74 / 45.63 / — | — | — | — |
| [Direct 120B](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26acf-75aa-76cd-b949-18f79f89b822%22%5D) | 8 / 8 | 5 | 1/2 | 22.74 / 22.10 / 39.35 | 42 | 161 | 33,158 |
| [Direct 20B](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26acf-8aae-735a-a074-ba5cbf422089%22%5D) | 7 / 7 | 6 | 1/2 | 16.54 / 18.17 / 28.02 | 32 | 121 | 29,116 |
| [Pinned Gemini 2.5 Flash](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26ad1-c9d2-7b96-9fc7-d94883e1812a%22%5D) | 0 / 0 | 0 | 0/2 | 4.12 / 0.31 / 23.45 | 12 | 35 | 813 |
| [Restricted local selection](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26ad2-f601-74ec-bbdc-08c543cc90a3%22%5D) | 0 / 0 | 0 | 0/2 | 4.06 / 0.25 / 38.46 | 4 | 0 | 1,417 |
| [Hybrid, real Groq](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26ad6-46b1-72d1-bb25-6b67beaa52ff%22%5D) | 7 / 7 | 5 | 1/2 | 13.73 / 12.31 / 29.17 | 16 | 18.38 | 48,727 |

Failure times are not useful response latencies. Review-only means were 25.73,
18.06 and 9.76 seconds for 120B, 20B and hybrid. Both gateway-only batches ran
into provider quotas. Some calls returned 502. Once the worker eliminated every
eligible route it failed further cases without requesting inference. No named
dashboard chain was used. Hybrid excluded exhausted Google routes at startup.
It sent 18 gateway requests and received 16 parsed responses, including Agnes.
The other two attempts at Gemini Flash Lite failed. Parsed outputs still require
resource validation. Correct matching requires distinct choices and the correct
indexed target. Resolved media counts only reviewable drafts with zero missing
assets. A missing symbol is separate from a failed model lookup.

Direct 120B used 35 model invocations across ten goals, 77 HTTP attempts and
49.84 seconds of request time after first attempts, separate from the 161 seconds
waiting. Direct 20B used 31 invocations, 61 attempts and 25.01 seconds of repeat
requests. Hybrid used 44 invocations, 61 attempts and 45.69 seconds of repeat requests.
The table below sums reported usage for direct 120B. Reasoning is part of output.
The gateway sometimes reports a larger total than the sum of input and output.
No reliable cost was available.

| Node | Responses reporting usage | Input | Output | Reasoning | Provider completion s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Planner | 10 | 7,195 | 5,262 | 4,556 | 11.40 |
| Retrieval | 8 | 2,070 | 1,761 | 1,518 | 3.67 |
| Vocabulary | 4 | 2,265 | 2,683 | 1,913 | 5.60 |
| Story | 1 | 487 | 1,125 | 855 | 2.35 |
| Exercise | 10 | 5,903 | 4,407 | 3,857 | 10.17 |

The earlier Adam draft used 5,274 input and 2,958 output tokens including 2,369
reasoning tokens. A single draft could exceed 8,000 TPM. The new retrieval prompt
exposes three relevant tools instead of fourteen. Its Adam input fell from 614
to 273 tokens including tool schemas and prompt. Board positions, internal IDs and
full retrieval payloads stay outside LLM inputs. The revised story input fell from
1,045 to 534 tokens. A live exercise call waited 10 seconds after a 429 and reported
about one second of completion time.

Only the classroom help and teacher confusion cases explicitly required a story
in this comparison. This is an evaluation assumption. 20B planned a classroom
story, yet missed the confusion story and picked a generic desire for hunger and
bread. Its two stories overall do not establish reliable task selection. The
120B and hybrid classroom stories were sequences of isolated labels. Hybrid also
used English for a break instruction and proposed Latin-script refusal labels.
The final version rejects these patterns and requests bounded repair. This can also
reject mixed-script names and code switching. The original direct comparisons
preceded a correction for nested Groq tool errors. A [later 120B run](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26ad7-620b-7165-bea5-38cfbc66ac5e%22%5D)
hit the daily token limit on the first goal with Retry-After 392 seconds. The
remaining nine attempts made no model requests during cooldown. The final checks
have automated coverage. Live quality after those changes remains unmeasured.
No LLM judge score was used given the invalid earlier judge trials. Inspect
semantic fit, Derja and narration with a native speaker and caregiver.

### Live publication checks

The following synthetic Adam runs completed before the final language checks.
All resumed from PostgreSQL, published after scripted approval, downloaded Azure
audio with an authorized session and returned indexed Opik traces. The direct run
required revision. The two gateway runs succeeded on their first drafts after
earlier unsuccessful test runs. No real child information was used.

| Path | Run ID | Pages / choices | Audio bytes | Traces |
| --- | --- | ---: | ---: | ---: |
| Direct 120B | 4ebdd974-93cf-4e66-a311-b4ce67063a4c | 4 / 4 | 21,024 | 3 |
| Gateway, Google gemini-3.5-flash | a3a895d9-c347-4fcf-84c4-540e0dda590f | 3 / 3 | 31,824 | 2 |
| Simulated Groq 429, Google gemini-3-flash-preview | 7ae2cbdb-a109-4ba6-981c-8eee1dd22ac8 | 4 / 3 | 44,064 | 2 |

For a demo keep 120B primary. Check quota and run the synthetic test before
presenting. Enable hybrid only when a verified fallback is available. Keep an
approved synthetic example for an offline demonstration. No tested route met
the historical review rate in the ten-case comparison.

## On-demand pictograms

The existing personalization workflow resolves vocabulary and catalog symbols first.
For missing images it calls Cloudflare Workers AI FLUX.1 schnell directly with
`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` from `backend/.env`, not through
FreeLLMAPI. The gateway metered each image at a flat 1,000 neurons against a 9,000
daily cap (about 9 images a day) while Cloudflare charged about 110. Missing
credentials or an unexpected response fail closed. Keep the token out of the
client and repository.

### Run the prototype

Run these commands in `backend/` against the configured PostgreSQL database
and Supabase project. The existing PostgreSQL connection must support sessions
for the graph checkpointer. Keep `SUPABASE_SECRET_KEY` on the server.

```sh
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m scripts.migrate_pictograms
.venv/bin/python -m scripts.migrate_pictograms --apply
```

The dry run validates local files. Apply creates or checks the private
`kelma-pictograms` bucket, uploads immutable objects, verifies the downloaded
SHA-256, then records each object key in its own transaction. Rerunning skips
migrated rows. Keep the original files. Legacy generated rows without provable
ownership and review state are withheld. UUIDs and tile positions stay intact.

Use `APP_ENV=hackathon` and `ALLOW_DEMO_SYMBOLS=true` for the prototype.
Production defaults to strict validation and ignores the demo flag.
Use `PICTOGRAM_STORAGE=supabase` for new files. The local mode supports
isolated tests. The backend authorizes the signed-in Clerk user before
serving images through `GET /api/v1/pictograms/{id}/image`. Private images
are never part of general catalog search. Drafts are limited to the original
child and run, approved images to the same child. Rejection or revision
retires pending images.

### Review and retry

Send a stable optional UUID `request_id` on retries of `POST /api/v1/agents/plan`.
Each batch draws at most `IMAGE_LIMIT` images (default 4). Missing labels
stay in `media_requirements`. Post the current `draft_version` to
`/api/v1/agents/runs/{id}/complete-media` and poll until review resumes.
This preserves the plan, approval, stories, exercises and positions. Review
the new version before approving. The UI offers **كمّل التصاور الناقصة**.

Validated PNGs are staged in the server-only `MEDIA_ROOT/.pictogram-retry`
directory until PostgreSQL commits. Keep that directory across retries.
A per-request PostgreSQL lock serializes duplicate draws. After a timeout
or rollback, a retry can verify an existing immutable object and commit
the row without drawing again. A crash before staging can still require a
new provider call. Share the same media root across workers.

### Synthetic restart check

Use the disposable local test database only. The suite rebuilds its schema.
The opt-in demo uploads five synthetic shapes to the configured private
bucket, starts two FastAPI processes in sequence, and compares approved
UUIDs, board positions and downloaded hashes. The model, image responses,
speech and Clerk signing key are synthetic. No provider credentials are
needed for inference. For the optional component check, expose Playwright
and esbuild to Node via `NODE_PATH` and use installed Chromium.

```sh
.venv/bin/python -m pytest -q
DEMO_BROWSER=1 .venv/bin/python -m pytest -q -s tests/live_pictograms.py
```

### Historical checks before private storage, 12 December 2026

| Check | Result |
| --- | --- |
| Gateway endpoint | `/v1/images/generations` exists. Its model list does not include image models. A pinned `@cf/black-forest-labs/flux-1-schnell` returns `502 no usable keys` until the Cloudflare key is added to the gateway. |
| Cloudflare credentials, direct call | 200 in 1.9 s, a 151 KB JPEG from `flux-1-schnell` (synthetic prompt). |
| End-to-end workflow, live (gateway `auto`, limit 1) | Goal "يطلب الماء بالكلام". Words resolved: `نحب` generated (Pollinations `sana`, 3.5 s), stored, and used in the exercise draft. 3 words reported in `media_requirements` (`limit`). The run reached `awaiting_approval`. The `images` metadata is on the Opik `validate` span. The watermarked test image was deleted afterwards. |
| Unit tests | `tests/test_pictures.py`: image validation, the limit, a provider failure kept as unresolved, and reuse by a later workflow. Synthetic data, no provider calls. |
| Regression suite | 107 passed (105 existing + 2 new). |



## Implementation map

All paths below are relative to backend/.

| Area | Files |
| --- | --- |
| Graph, validation and tools | app/ai_engineering/{factory,context,state,resources}.py and graphs/personalization.py |
| Persistence and worker | app/services/{agent_service,learning_plan_service}.py, app/repositories/agent_repository.py, app/main.py |
| Media | app/ai_engineering/pictures.py, app/services/{speech_service,pictogram_service}.py, app/repositories/pictogram_repository.py, app/schemas/pictogram.py |
| API and related supports | app/api/v1/router.py, app/api/v1/endpoints/{agents,pictograms,speech,support}.py, app/services/support.py |
| Data model | app/models/{__init__,agent,audio,pictogram}.py and alembic/versions/0002_personalization.py |
| Configuration | app/core/config.py, .env.example, .gitignore, pyproject.toml, uv.lock |
| Scripts | scripts/{smoke_ai,test_azure_tts,starter_audio,import_symbols}.py |
| Tests | tests/conftest.py, tests/test_{agent_guards,catalog,personalization,providers,restart,support}.py, tests/live_personalization.py, tests/synthetic_goals.json |

Run IDs and thread IDs are distinct. Each graph execution rebinds services to the authorized
actor. The review node only interrupts and consumes a server-recorded decision. A locked
transaction records a decision once. Publication independently locks grants and checks the
approved snapshot, word ownership, available slots, media and audio before exposing resources.
Proposed vocabulary lives in LearningPlan.plan until publication. This keeps drafts outside
the existing board and vocabulary queries. A new revision archives its predecessor.

## Synthetic evaluation, 12 December 2026

One generation per model on the same [ten goals](../backend/tests/synthetic_goals.json).
Both used the seeded 24-word board with demo symbols enabled. These timing samples
include provider retries and rate limiting, exclude approval and speech, and precede
the fix for composed phrases. Some runs waited for the provider's token budget.
The numbers below come from the original executions and Opik replays of their saved
drafts. Replays do not time model calls.

| Metric | [120B replay](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26a95-7237-757b-b430-0188bed280dc%22%5D) | [20B replay](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26a95-84ba-766e-92d4-72d4d547cffd%22%5D) |
| --- | ---: | ---: |
| Reached review | 9/10 | 8/10 |
| No unresolved demo media | 5/10 | 6/10 |
| Correct matching key | 9/10 | 8/10 |
| Distinct vocabulary covering all choices | 9/10 | 8/10 |
| Story included | 6/10 | 0/10 |
| Mean seconds per attempt | 46.74 | 41.22 |
| Median seconds per attempt | 45.63 | 37.37 |

Keep 120B as the default. The 20B run omitted a classroom story, targeted ماما
for discomfort and failed to produce reviewable bread and play drafts. The 120B
water case exhausted exercise repairs after treating نحب ماء as a new label.
The resolver now splits such phrases only if every token exists and the phrase
itself does not. The baseline also exposed an overly general bread preference
target (نحب) and a confusion story with isolated labels instead of a coherent scene.
Semantic relevance needs adult review even when every structural check passes.

The [successful synthetic trace](https://www.comet.com/opik/api/v1/session/redirect/projects/?trace_id=01a26a80-4206-7992-ba59-f9eac57171b4)
showed authorized context tools, a redundant additional profile lookup, five symbol
lookups and four GPT-OSS calls (5,317 tokens total). Opik returned no estimated cost.
The separately verified revision run 98290d81-a4ad-4a06-a1df-f7db27d49c22 had three
traces for generation, revision and publication. No dashboard UI verification was performed.

The final live run 751eebab-23fe-4213-85b4-5a5d2508dfdd took 64.45 seconds including
test setup. The first draft needed three missing symbols. A scripted caregiver requested
a revision using عاوني. Version 2 reused four words and published a three-page story
and a matching exercise with four choices. An authorized download returned 29,952 bytes.
The test waited for indexing and read back all three Opik traces. This used real Groq
and Azure calls, a synthetic profile, local PostgreSQL, demo glyphs and locally signed
Clerk-format sessions through the Clerk SDK. There was no browser login or Supabase write.
The optional live run emitted SDK warnings including Opik's deprecated Pydantic calls.

The first GEval rubric scored the presence of a critique and was discarded. A corrected
Groq judge passed a water positive control but produced incomplete results. Do not rank
the models by those scores. The replay counts measure structure and media availability.
They cannot establish pictogram relevance, story coherence or spoken Derja quality.
Have a native speaker review text and audio, then review symbol suitability with caregivers.
This exercise provides no clinical validation.
