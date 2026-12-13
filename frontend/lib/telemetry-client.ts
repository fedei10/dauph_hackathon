"use client";
/**
 * Browser-side telemetry: window errors, unhandled rejections and failed API
 * calls are posted to /api/telemetry, which forwards them to Loki via OTLP.
 * Each API call carries a W3C traceparent so backend spans join the same trace.
 */

const SECRET_PATTERNS: [RegExp, string][] = [
  [/bearer\s+[A-Za-z0-9._~+/=-]+/gi, "Bearer [redacted]"],
  [/sk-[A-Za-z0-9_-]{8,}/g, "sk-[redacted]"],
  [/(api[_-]?key|token|secret|password|passwd|authorization|credential)(["'\s]*[:=]["'\s]*)([^\s"',}]+)/gi, "$1$2[redacted]"],
  [/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/g, "[redacted-jwt]"],
  [/[\w.+-]+@[\w-]+\.[\w.]+/g, "[redacted-email]"],
];

function redactText(value: string): string {
  let out = value;
  for (const [pattern, replacement] of SECRET_PATTERNS) out = out.replace(pattern, replacement);
  return out;
}

/** W3C traceparent for one API call: the backend adopts it as the remote parent. */
export function newTraceparent(): string {
  const traceId = crypto.randomUUID().replaceAll("-", "");
  const spanId = crypto.randomUUID().replaceAll("-", "").slice(0, 16);
  return `00-${traceId}-${spanId}-01`;
}

let lastTraceparent: string | null = null;
export function setLastTraceparent(traceparent: string): void {
  lastTraceparent = traceparent;
}

function send(event: Record<string, unknown>): void {
  try {
    void fetch("/api/telemetry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...event,
        traceparent: lastTraceparent,
        path: typeof window !== "undefined" ? window.location.pathname : undefined,
        ts: Date.now(),
      }),
      keepalive: true,
    }).catch(() => {});
  } catch {
    // Telemetry must never break the app.
  }
}

/** Errors thrown only by browser extensions (e.g. "reading 'M_ID'") are not ours: ~98% of Loki noise. */
export function isExtensionNoise(stack: string | undefined, origin: string): boolean {
  return !!stack && /(chrome|moz|safari-web)-extension:\/\//.test(stack) && !stack.includes(origin);
}

let installed = false;
export function installErrorReporting(): void {
  if (installed || typeof window === "undefined") return;
  installed = true;
  window.addEventListener("error", (event) => {
    const stack = event.error instanceof Error ? event.error.stack : undefined;
    if (isExtensionNoise(stack ?? event.filename, window.location.origin)) return;
    send({
      type: "browser.error",
      message: redactText(event.message || "unknown error"),
      stack: event.error instanceof Error ? redactText(event.error.stack ?? "") : undefined,
    });
  });
  window.addEventListener("unhandledrejection", (event) => {
    const reason: unknown = event.reason;
    if (reason instanceof Error && isExtensionNoise(reason.stack, window.location.origin)) return;
    send({
      type: "browser.unhandledrejection",
      message: redactText(reason instanceof Error ? reason.message : String(reason)),
      stack: reason instanceof Error ? redactText(reason.stack ?? "") : undefined,
    });
  });
}

/** Called by lib/api.ts when the backend answers 5xx. */
export function reportApiError(info: { path: string; status: number; message: string }): void {
  send({ type: "api.error", ...info, message: redactText(info.message) });
}
