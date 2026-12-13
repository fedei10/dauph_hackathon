# Kelma — agent notes

AAC app: FastAPI backend (`backend/`), Next.js frontend (`frontend/`),
LangGraph personalization agents with LangSmith tracing.

## Observability (Grafana LGTM + OpenTelemetry)

A local Grafana LGTM stack collects telemetry from both services:

- **Stack**: `backend/Grafana/docker-compose.yml` (`docker compose up -d` in
  that folder). Grafana on `http://localhost:3030` (admin/admin), OTLP HTTP on
  `:4318`, OTLP gRPC on `:4317`.
- **Backend**: `app/core/telemetry.py` (`configure_otel` in `main.py`) exports
  traces→Tempo, logs→Loki, metrics→Mimir. FastAPI, SQLAlchemy, httpx,
  LangChain/OpenInference (LangGraph nodes, LLM calls, tools) are instrumented.
  LangSmith tracing is preserved — OpenInference exports a parallel copy.
- **Frontend**: `frontend/instrumentation.ts` + `lib/telemetry-node.ts`
  (@vercel/otel) export server traces; `lib/telemetry-client.ts` reports
  browser errors and failed API calls via `app/api/telemetry/route.ts`.
- **Correlation**: `lib/api.ts` sends a W3C `traceparent` header per API call;
  the backend adopts it (`remote_context` in `agent_service.py`), and queued
  agent runs carry it into the `agent.run` span. Loki log entries carry
  `trace_id`/`span_id` labels matching the Tempo trace.
- **Redaction**: span attributes and log records pass through redaction
  (credentials, tokens, JWTs, emails, query strings, prompt/payload attributes
  are stripped) before export.
- **Health checks**: `GET /api/v1/health` and
  `GET /api/v1/health/otel-check` (`?fail=true` triggers a controlled error,
  disabled when `APP_ENV=production`).
- **Stack self-test**: `backend/Grafana/connection.py`.

## Grafana MCP (read-only)

The official `mcp-grafana` server is configured read-only
(`--disable-write`, search/datasource/loki/tempo/prometheus tools only) for
Claude Code (`~/.claude.json`) and Codex (`~/.codex/config.toml`), pointing at
`http://localhost:3030` with a Viewer service-account token.

### Before fixing a runtime bug

Do NOT start by reading code. First query Grafana through the MCP server:

1. Search Tempo for the failing trace (`trace by service`, or by error).
2. Pull the trace waterfall — find the failing span, its exception event and
   duration; check DB/httpx/LLM child spans for the root cause.
3. Query Loki with `{service_name="kelma-api"} | trace_id="<id>"` or the
   equivalent for `kelma-web`. Apply the trace filter after the stream selector
   because local LGTM stores it as structured metadata (every response has an
   `X-Trace-Id` header; 500 bodies carry `data.trace_id`). One `kelma.access`
   line per request has `http_route`, `http_status`, `duration_ms`, `user_id`,
   `child_id` and `error` (the 4xx reason). Use it for correlated logs and stack
   traces (`exception.stacktrace` is a stream label).
4. Only then open the code — you will know which file/function to read.

If Grafana/MCP is unreachable, say so and fall back to local logs
(`docker compose logs` is not needed — the app logs to stdout as usual).

## Mandatory bug-fixing protocol

Use synthetic profiles and generated recordings. Keep credentials, child data,
cookies, request bodies and recordings out of shared reports. Preserve existing
work. Never point pytest at an application database.

For every defect, including one found during development, follow these steps.

1. Reproduce the symptom and record the smallest input, expected behavior, actual
   result, environment and starting revision.
2. Before opening runtime code, follow the Grafana steps above. Correlate the
   browser request, trace ID, failing span and logs. If telemetry is unavailable
   or disabled in tests, say so and use local logs and Playwright evidence.
3. Identify the root cause. Keep hypotheses separate from reproduced failures.
4. Write a focused regression test and observe it fail for the expected reason.
5. Make the smallest justified fix. Preserve authorization, human approval,
   idempotency and retry limits.
6. Run the affected tests and verify the original symptom is gone.
7. Run the relevant regression suite. Use `make quality` for cross-service
   changes. Regenerate API types with `npm --prefix frontend run api:types`
   when the OpenAPI contract changes. Never weaken assertions, skip failing
   tests, hide errors or raise timeouts to get a passing run.
8. Report the cause, fix, commands, actual results and outstanding failures.
   Identify any simulated provider and any live integration left unverified.

See [docs/QUALITY.md](docs/QUALITY.md) for the isolation model and evidence paths.
