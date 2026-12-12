# Reviewed presentation preferences and prompt experiments

## Run locally

Run these commands from the repository root. The optimization group is optional for
the API. The first embedding command downloads model weights. The worker uses
local files only. Keep the same working directory or set an absolute `MEMORY_EMBED_CACHE`.

```bash
cd backend
uv sync --locked --group optimization
.venv/bin/python -m scripts.check_memory --download
.venv/bin/python -m scripts.check_memory
make test-db
.venv/bin/python -m pytest -q --tb=short --show-capture=no
env -u KELMA_ABLATION -u KELMA_CASE .venv/bin/python -m pytest -qs tests/ablation.py tests/live_ablation.py
```

Tests reset only the loopback PostgreSQL test database (default `kelma_test` on
port 55432). Run them serially. The HTTP comparison uses synthetic responses by
default. No external model calls are needed for either test command.

For a **synthetic demo database** configured as in [the engine guide](AI_ENGINE.md#demo),
apply migration 0003 and opt in explicitly. Never use the resettable test database for the application.

```bash
.venv/bin/alembic upgrade head
AGENT_MEMORY_ENABLED=true AGENT_CONTEXT_ENABLED=true .venv/bin/uvicorn app.main:app
```

The default is `AGENT_MEMORY_ENABLED=false`. With it enabled, the configured provider
receives bounded approved history and feedback for extraction. It can receive approved
presentation choices for planning, stories and exercises. The PII filters cover email,
credit card, IP address and URL patterns. Free text may still contain names or other
identifiers. These filters do not anonymize clinical data. Keep external experiments and
traces synthetic. Normal API runs do not enable the Opik callback.

## Architecture and compatibility

The locked stack used here includes LangChain 1.6.0, langchain-core 1.9.4,
LangGraph 1.3.3, langgraph-checkpoint-postgres 3.3.0, LangMem 0.0.30,
Trustcall 0.0.39, FastEmbed 0.9.1, Opik 2.4.18 and optional opik-optimizer 3.2.0.
Trustcall still imports Send through a deprecated LangGraph path. Check compatibility
again before LangGraph 2.

1. The existing graph commits publication through the existing approval checks.
   After completion, the worker reads up to three approved plans and up to four
   approval or revision comments on this run. A single uncommented plan is
   insufficient. Extraction is best effort. It can occupy the worker until the model
   deadline and is not queued for retry after a crash. Failure leaves publication intact.
2. [LangMem's memory manager](https://github.com/langchain-ai/langmem/blob/main/src/langmem/knowledge/extraction.py)
   receives existing approved structured memories for consolidation. One step can propose
   inserts or updates. Deletes are disabled. The service saves up to three **pending**
   proposals. Pydantic and PostgreSQL constrain values to matching choices (two or four),
   story length (short or longer) and perspective (first or third person).
   No tool writes child profile fields, permissions, diagnoses, safety instructions or policy.
   [Mem0](https://github.com/mem0ai/mem0/blob/main/mem0/memory/main.py) offers its own
   extraction, update and vector storage path. LangMem allows a proposal-only step
   with the existing transaction and review model. No second memory SDK was installed.
3. [Caregiver review](API.md#caregiver-memory-review) requires the existing child access
   checks and row locks. The source run and a partial unique index prevent duplicate
   writes on replay and conflicting active values. No approved values are written back
   to the profile. Disclosure to the model is advisory. The current request takes priority.
4. A LangChain InMemoryVectorStore embeds **five public topic descriptions** with
   FastEmbed's multilingual MiniLM-L12-v2 locally. It retrieves a topic by semantic
   similarity to the redacted goal. Specific approved preferences override general
   ones only above the inclusive `MEMORY_MIN_SCORE=0.37` threshold. Below it or on
   embedding failure, only general choices apply. This is topic-level retrieval for
   a closed schema. It cannot retrieve arbitrary autobiographical facts.
5. [LangGraph node caching](https://docs.langchain.com/oss/python/langgraph/graph-api#node-caching)
   reuses only the exact query's topic and score for 300 seconds per child and worker. The
   independent lookup runs without the parent's synchronous checkpoint mode. The
   parent still uses synchronous PostgreSQL checkpoints. Every generation rechecks
   authorization and approved rows. No grants, review operations, publication, model
   responses or child memory rows are cached. Existing audio caching is unchanged.
   [Redis](https://redis.io/docs/latest/integrate/langgraph/) would allow shared state.
   This test did not demonstrate a need for a shared cache or distributed limiter.
6. [LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
   targets the create_agent loop. The existing StateGraph invokes the public PII,
   model limit and tool limit hooks explicitly. The limit defaults are ten logical
   model calls per Inference instance and ten model-selected tool calls per instance.
   A resume creates a fresh instance. Trusted fixed profile reads are outside the selected
   tool budget. LangChain Runnable retries only read-only OperationalError failures once.
   Existing Groq retries, cooldowns and verified gateway routing remain responsible for
   model failover. Adding ModelRetryMiddleware or ModelFallbackMiddleware would layer
   another request budget over them. Extraction has separate caps of one model request
   plus at most one summary request and no client retries.
7. `AGENT_CONTEXT_ENABLED=true` drops empty fields and trims newest-first active titles
   to about 150 tokens with trim_messages. Current goal, feedback, exact vocabulary and
   validation errors stay available. LangMem asummarize_messages handles long extraction
   history with a 700-token trigger, 800-token context target and 150-token summary
   limit. The graph stores structured workflow state, so there is no general chat
   transcript to summarize. PII protection stays on when compaction is disabled.

## Observations on 12 December 2026

The original 90 backend tests passed before the changes. The final suite passed
105 tests plus five scripted comparison tests and five mocked HTTP comparisons.
The lockfile and installed dependencies passed consistency checks. Ruff passed on
the changed Python files. Four existing findings remain in `app/db/base.py`,
`app/repositories/base_repository.py` and `app/schemas/common.py`.

[Five Opik experiments](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26af3-041d-7bda-b59a-e5beadbd458a%22%2C%2201a26af3-13c0-709e-bc94-90098799b605%22%2C%2201a26af3-22f8-753f-8865-e53240d251b7%22%2C%2201a26af3-34a6-7528-b592-d53d438be7ac%22%2C%2201a26af3-5b91-700d-93ca-a2c74f44a4f7%22%5D) used the same ten
`Kelma synthetic goals v1` inputs and a fresh synthetic child per arm. We read back
10 rows and 100 numeric measurements per arm. One prior plan was published with fake
speech and a school-only two-choice preference approved through the review endpoint.
Each goal ran on an independent checkpoint thread. All arms used the same scripted
responses and local PostgreSQL. D and E inserted the rejected candidates into test
prompts only. A disables the two feature switches while retaining the current guards.

| Arm | Drafts ready | School preference shown | Other goals shown | Hits / lookups | Estimated input | Mean ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A baseline | 10/10 | 0/2 | 0/8 | 0/0 | 9,198 | 187.5 |
| B memory | 10/10 | 2/2 | 0/8 | 12/22 | 9,476 | 245.3 |
| C context | 10/10 | 0/2 | 0/8 | 0/0 | 9,072 | 167.6 |
| D candidate prompts | 10/10 | 0/2 | 0/8 | 0/0 | 10,038 | 153.5 |
| E combined | 10/10 | 2/2 | 0/8 | 12/22 | 10,192 | 180.6 |

Times cover submission to a reviewable draft, excluding human approval, speech and
publication. These single local runs cannot establish provider latency gains.
Each arm had 32 scripted calls and 978 estimated output tokens. LangChain estimates
cover task instructions, JSON and fixture replies, excluding provider wrappers, tool
schemas and reasoning. C trimmed 126 estimated tokens (1.37%). E increased the estimate
by 994 (10.8%). B and E each achieved 54.5% exact lookup hits. Preference visibility
was consistent across both independent school tasks. Scripted responses cannot show
whether a live model obeys preferences, reduces repeated corrections, selects the right
tool, improves Derja or completes more tasks. No live rate limits or billed token counts
can be inferred from this replay.

The local retrieval smoke check matched four of six Arabic-script Tunisian goals,
one French goal and one English goal. It abstained on `نحب نشرب ماء` (0.323),
`كرشي توجع فيا` (0.337) and `nheb nechreb mé` (0.300). Both unrelated goals
abstained. The repeated query hit the cache. This exploratory sample informed the
threshold. It is too small for a dialect accuracy claim. Seek native review and a
separate Arabizi test set before widening coverage.

## Bounded optimization

[Opik optimization runs](https://www.comet.com/docs/opik/development/optimization-runs/overview)
recorded the MetaPrompt trials. GEPA's reflective search and hierarchical reflective
prompt optimization (HRPO) remain options for a larger labeled dataset. MetaPrompt
allowed one candidate per task, one trial, one scored example and one worker. The
optimizer received only the planner or story task instruction. The shared safety
instruction was restored in the held-out test. Authorization and publication were
never optimization inputs. No prompt was deployed.

The budget was **24 Groq HTTP attempts total**, including failed setup attempts, one
held-out comparison and a LangMem smoke call. No 429 was observed. The experiment
used GPT-OSS 20B, temperature 0.2 for tasks and 0.3 for generation of candidates.
This used direct Groq to keep the model constant. FreeLLMAPI routing was excluded.
SDK retry parameter and structured-output incompatibilities consumed part of the
budget. The evaluation helper confines LiteLLM and HTTPX compatibility hooks to
an isolated experiment process. No financial cost was measured.

The training and selection splits each contain ten synthetic contexts, distinct from
the existing ten held-out goals. One selection example per task is a wiring test.
The planner metric gives equal weight to nonempty words, exercise inclusion, expected
story inclusion and using only available words. The story metric checks page count,
the expected word, distinct text and multiword text. A schema failure scores zero.
These partial checks cannot certify safety, semantic relevance, or natural Derja.

* The first planner went from 0.75 to 1.00 by referring to the unavailable
  `{interaction}` label. Discarded. The current helper keeps labels outside the inputs.
* The [revised planner](https://www.comet.com/opik/api/v1/session/redirect/optimizations/?optimization_id=01a26aeb-5adc-709a-be32-2100cf23820c&dataset_id=01a26aeb-4519-765a-aa11-7ceee55694e8)
  tied 0.75 and specialized all goals to water.
* The [story candidate](https://www.comet.com/opik/api/v1/session/redirect/optimizations/?optimization_id=01a26ae9-6e64-7d60-aa3d-8dc6be4ba1ae&dataset_id=01a26ae4-e383-778b-a56c-905349c53b77)
  scored 0.75 against 1.00. It also mentions the unavailable label and conflicts
  with the one-word story scenario. Both candidate texts are preserved in
  [the rejected test fixtures](../backend/tests/rejected_candidates.json).
* On [one held-out school goal](https://www.comet.com/opik/fedi-bellakhel/experiments/01a26a83-1c10-76fd-a34c-74b22ec3fa66/compare?experiments=%5B%2201a26aec-5bdd-7568-ab02-ec252db89a39%22%5D),
  the baseline planner scored 1.00 (501 input, 228 output, 1.022 s) and selected
  story and exercise with عاوني. The baseline story scored 0.50 (408 input,
  147 output, 0.530 s). Its repeated page text fails the graph validator.
  The candidate planner scored 0.75, then the candidate story returned HTTP 400.
  The candidate pair was incomplete. The separate live memory extraction also
  returned HTTP 400. No cause or live extraction success has been established.
  The graph, actual LangMem manager, tool parsing and review flows passed with
  synthetic model replies. No live A–E improvement is established.

### Commands for a new allocation

The original budget is exhausted. Use the following only for a separately budgeted
experiment from `backend/` with Opik and Groq credentials configured locally.
Run serially in a separate process. Keep one directory for all stages of the allocation.
The HTTP ledger covers the pinned Groq transport, including retries, and stops on
401, 403 or 429. The fixture and SDK versions are pinned by `uv.lock`.
The optimizer needs roughly six requests if both trials succeed immediately.

```bash
export KELMA_BUDGET_DIR="$(mktemp -d)"
export LITELLM_LOCAL_MODEL_COST_MAP=True
.venv/bin/python - <<'PY'
import json, os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(".env")
os.environ["OPIK_TRACK_DISABLE"] = "false"
import opik
from tests.optimization import optimize
directory = Path(os.environ["KELMA_BUDGET_DIR"])
client = opik.Opik()
for name in ("planner", "story"):
    record = optimize(client, name, directory)
    (directory / f"{name}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    print(name, record["initial"], record["best"], record["link"])
opik.flush_tracker()
PY
```

Inspect saved candidates before using them in any evaluation. D/E always read the
checked-in rejected fixture, never a newly generated winner. The separate opt-in
command below runs **one** synthetic case across all arms with a maximum of four
calls each, no provider retries or schema repairs. Reserve 20 remaining attempts
for it, or stop after optimization. A freshly allocated directory can also be used
for this comparison alone. Both commands share the same 24-request ceiling when
run under the same directory. Do not run parallel jobs or use pytest-xdist.

```bash
KELMA_ABLATION=groq KELMA_CASE=0 .venv/bin/python -m pytest -qs tests/live_ablation.py
```

The live comparison records selected tasks and tools, schema/tool failures, completion,
reuse, preference visibility, two-choice consistency, attempts, rate limits, cache hits,
latency and available usage in `case-*.json`. Missing usage is null. All live cases
use a synthetic approved fixture and stop at draft review. They do not simulate a
caregiver's decision. Repeated caregiver corrections and dialect quality need
independent labeled review. No clinical or authorization scoring is delegated to a model.
