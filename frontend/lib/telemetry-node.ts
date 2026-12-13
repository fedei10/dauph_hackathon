/**
 * Server-side OpenTelemetry for the Next.js app: traces via @vercel/otel to
 * Grafana Tempo, logs via OTLP/HTTP to Loki. Imported only when
 * NEXT_RUNTIME === "nodejs" (see instrumentation.ts).
 */
import { registerOTel } from "@vercel/otel";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { trace } from "@opentelemetry/api";

const ENDPOINT = (process.env.OTEL_EXPORTER_OTLP_ENDPOINT ?? "http://localhost:4318").replace(/\/$/, "");
const SERVICE = "kelma-web";

const SECRET_PATTERNS: [RegExp, string][] = [
  [/bearer\s+[A-Za-z0-9._~+/=-]+/gi, "Bearer [redacted]"],
  [/sk-[A-Za-z0-9_-]{8,}/g, "sk-[redacted]"],
  [/(api[_-]?key|token|secret|password|passwd|authorization|credential)(["'\s]*[:=]["'\s]*)([^\s"',}]+)/gi, "$1$2[redacted]"],
  [/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g, "[redacted-jwt]"],
  [/[\w.+-]+@[\w-]+\.[\w.]+/g, "[redacted-email]"],
];

export function redactText(value: string): string {
  let out = value;
  for (const [pattern, replacement] of SECRET_PATTERNS) out = out.replace(pattern, replacement);
  return out;
}

function hexId(bytes: number): string {
  const buf = new Uint8Array(bytes);
  crypto.getRandomValues(buf);
  return Array.from(buf, (b) => b.toString(16).padStart(2, "0")).join("");
}

function parseTraceparent(traceparent: string | null): { traceId: string; spanId: string } | null {
  if (!traceparent) return null;
  const parts = traceparent.trim().split("-");
  if (parts.length !== 4 || parts[0] !== "00") return null;
  return { traceId: parts[1], spanId: parts[2] };
}

type OtelValue = { stringValue: string } | { intValue: string } | { boolValue: boolean };

/** Fire-and-forget OTLP/HTTP log record. Never throws: telemetry must not break the app. */
export async function emitOtlpLog(opts: {
  severityText: string;
  severityNumber: number;
  body: string;
  attributes?: Record<string, string | number | boolean>;
  traceId?: string;
  spanId?: string;
}): Promise<void> {
  try {
    const active = trace.getActiveSpan()?.spanContext();
    const now = BigInt(Date.now()) * BigInt(1_000_000);
    const payload = {
      resourceLogs: [
        {
          resource: {
            attributes: [{ key: "service.name", value: { stringValue: SERVICE } satisfies OtelValue }],
          },
          scopeLogs: [
            {
              scope: { name: "kelma-web" },
              logRecords: [
                {
                  timeUnixNano: now.toString(),
                  observedTimeUnixNano: now.toString(),
                  severityNumber: opts.severityNumber,
                  severityText: opts.severityText,
                  body: { stringValue: redactText(opts.body).slice(0, 4096) },
                  attributes: Object.entries(opts.attributes ?? {}).map(([key, value]): { key: string; value: OtelValue } => ({
                    key,
                    value:
                      typeof value === "number"
                        ? { intValue: String(value) }
                        : typeof value === "boolean"
                          ? { boolValue: value }
                          : { stringValue: String(value) },
                  })),
                  traceId: opts.traceId ?? active?.traceId ?? hexId(16),
                  spanId: opts.spanId ?? active?.spanId ?? hexId(8),
                },
              ],
            },
          ],
        },
      ],
    };
    await fetch(`${ENDPOINT}/v1/logs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    // Collector unreachable — drop the record.
  }
}

const SEVERITY: Record<string, number> = { debug: 5, info: 9, log: 9, warn: 13, error: 17 };

/** Mirror console output into Loki so `next dev`/`next start` logs are searchable. */
function bridgeConsole(): void {
  for (const level of ["debug", "log", "info", "warn", "error"] as const) {
    const original = console[level].bind(console);
    console[level] = (...args: unknown[]) => {
      original(...args);
      const body = args
        .map((a) => (a instanceof Error ? `${a.name}: ${a.message}\n${a.stack ?? ""}` : typeof a === "string" ? a : JSON.stringify(a)))
        .join(" ")
        .slice(0, 2048);
      void emitOtlpLog({
        severityText: level.toUpperCase(),
        severityNumber: SEVERITY[level],
        body,
        attributes: { "log.level": level, "log.logger": "console" },
      });
    };
  }
}

export function registerNodeTelemetry(): void {
  registerOTel({
    serviceName: SERVICE,
    traceExporter: new OTLPTraceExporter({ url: `${ENDPOINT}/v1/traces` }),
    attributes: { "deployment.environment": process.env.APP_ENV ?? "development" },
  });
  bridgeConsole();
}

/** instrumentation.ts hook: server-side render/route errors -> Loki with trace context. */
export async function reportServerError(
  err: unknown,
  request: { path: string; method: string; headers: Record<string, string | string[] | undefined> },
  context: { routerKind?: string; routePath?: string; routeType?: string; renderSource?: string },
): Promise<void> {
  const error = err instanceof Error ? err : new Error(String(err));
  const digest =
    typeof err === "object" && err !== null && "digest" in err ? String((err as { digest: unknown }).digest) : undefined;
  const headers = request.headers ?? {};
  const traceparent = typeof headers.traceparent === "string" ? headers.traceparent : null;
  const remote = parseTraceparent(traceparent);
  await emitOtlpLog({
    severityText: "ERROR",
    severityNumber: 17,
    body: `${error.name}: ${error.message}${digest ? ` (digest: ${digest})` : ""}`,
    attributes: {
      "exception.type": error.name,
      "exception.message": redactText(error.message).slice(0, 1024),
      "exception.stacktrace": redactText(error.stack ?? "").slice(0, 4096),
      "url.path": request.path,
      "http.request.method": request.method,
      ...(digest ? { "error.digest": digest } : {}),
      ...(context.routePath ? { "next.route": context.routePath } : {}),
      ...(context.routeType ? { "next.route_type": context.routeType } : {}),
      ...(context.routerKind ? { "next.router_kind": context.routerKind } : {}),
    },
    traceId: remote?.traceId,
    spanId: remote?.spanId,
  });
}

/** /api/telemetry route: browser errors and failed API calls -> Loki. */
export async function emitClientEvent(
  payload: Record<string, unknown>,
  traceparent: string | null,
): Promise<void> {
  const type = typeof payload.type === "string" ? payload.type : "client.event";
  const message = typeof payload.message === "string" ? payload.message : JSON.stringify(payload).slice(0, 1024);
  const remote = parseTraceparent(traceparent);
  await emitOtlpLog({
    severityText: type.includes("error") || type.includes("rejection") ? "ERROR" : "INFO",
    severityNumber: type.includes("error") || type.includes("rejection") ? 17 : 9,
    body: redactText(message).slice(0, 2048),
    attributes: {
      "event.name": type,
      ...(typeof payload.path === "string" ? { "url.path": payload.path } : {}),
      ...(typeof payload.stack === "string" ? { "exception.stacktrace": redactText(payload.stack).slice(0, 4096) } : {}),
      ...(typeof payload.status === "number" ? { "http.response.status_code": payload.status } : {}),
    },
    traceId: remote?.traceId,
    spanId: remote?.spanId,
  });
}
