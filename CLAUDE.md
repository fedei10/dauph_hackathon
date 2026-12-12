# Kelma — agent notes

See `AGENTS.md` — it is the single source of truth for project conventions,
including the observability setup and the Grafana-first debugging workflow.

## Observability (Grafana LGTM + OpenTelemetry)

Local stack: `backend/Grafana/docker-compose.yml` → Grafana
`http://localhost:3030`, OTLP `:4318`/`:4317`.

- Backend (`kelma-api`): traces→Tempo, logs→Loki via `app/core/telemetry.py`.
  Covers FastAPI requests, exceptions/stack traces, SQLAlchemy queries, httpx
  calls, LangGraph nodes/LLM/tool spans (OpenInference; LangSmith preserved).
- Frontend (`kelma-web`): server traces via `instrumentation.ts` +
  `lib/telemetry-node.ts`; browser errors and 5xx API calls via
  `app/api/telemetry/route.ts` + `lib/telemetry-client.ts`.
- Correlation: `traceparent` header per API call → shared trace ID across
  frontend, backend and queued agent runs; Loki entries carry `trace_id` labels.
- Credentials, tokens, prompts and user data are redacted before export.
- Self-test: `python backend/Grafana/connection.py` (add `--emit-test`).

## Grafana MCP (read-only)

`mcp-grafana` is configured with `--disable-write` for Claude Code and Codex
(`GRAFANA_URL=http://localhost:3030`).

### Before fixing a runtime bug

Query Grafana first — do not start by reading code:

1. Tempo: find the failing trace and inspect the error span, exception event,
   and child spans (DB, HTTP, LLM).
2. Loki: `{service_name="kelma-api"}` or `{service_name="kelma-web"}` filtered
   by `trace_id` for correlated logs and `exception.stacktrace`.
   Every request has one `kelma.access` line (`scope_name`) with `http_route`,
   `http_status`, `duration_ms`, `user_id`, `child_id` and `error` (the 4xx
   reason), e.g. `{service_name="kelma-api", scope_name="kelma.access", http_status=~"5.."}`.
   Responses carry `X-Trace-Id`; 500 bodies carry `data.trace_id`.
3. Then read the implicated code.
