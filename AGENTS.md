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
3. Query Loki (`{service_name="kelma-api"}` / `{service_name="kelma-web"}`)
   filtered by the trace's `trace_id` label (every response has an
   `X-Trace-Id` header; 500 bodies carry `data.trace_id`). One `kelma.access`
   line per request has `http_route`, `http_status`, `duration_ms`, `user_id`,
   `child_id` and `error` (the 4xx reason). Use it for correlated logs and stack
   traces (`exception.stacktrace` is a stream label).
4. Only then open the code — you will know which file/function to read.

If Grafana/MCP is unreachable, say so and fall back to local logs
(`docker compose logs` is not needed — the app logs to stdout as usual).
