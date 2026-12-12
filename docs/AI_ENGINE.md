# Kelma personalization handoff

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

## Implementation map

All paths below are relative to backend/.

| Area | Files |
| --- | --- |
| Graph, validation and tools | app/ai_engineering/{factory,context,state,resources}.py and graphs/personalization.py |
| Persistence and worker | app/services/{agent_service,learning_plan_service}.py, app/repositories/agent_repository.py, app/main.py |
| Media | app/services/{speech_service,pictogram_service}.py, app/repositories/pictogram_repository.py, app/schemas/pictogram.py |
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
