"""OpenTelemetry export to Grafana LGTM (Tempo traces, Loki logs).

LangSmith tracing is untouched: GraphTrace keeps sending allowlisted runs to
LangSmith while openinference exports the same graph executions to Tempo.
Everything leaving the process passes through the redacting span processor and
log filter first, so prompts, credentials and user data never reach Grafana.
"""

import logging
import os
import re
import time
from contextlib import suppress

from opentelemetry import trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanProcessor
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.trace import Link

from app.core.config import settings

log = logging.getLogger(__name__)

_configured = False

# Attribute keys whose values can carry prompts, payloads or user data. Span
# structure (names, models, token counts, latencies, statuses) is preserved.
_DROP_KEY_PARTS = (
    "input.value",
    "output.value",
    "input_messages",
    "output_messages",
    "llm.prompts",
    "retrieval.documents",
    "tool.parameters",
    "tool.arguments",
    "session.id",
    "user.id",
)
_SENSITIVE_KEY = re.compile(
    r"authoriz|cookie|token|secret|password|passwd|api[_-]?key|credential|session|jwt|bearer",
    re.IGNORECASE,
)
_URL_KEYS = {"http.target", "http.url", "url.full", "url.query", "server.address"}
_VALUE_PATTERNS = [
    (re.compile(r"bearer\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE), "Bearer [redacted]"),
    (re.compile(r"sk-[A-Za-z0-9_-]{8,}"), "sk-[redacted]"),
    (
        re.compile(
            r"(api[_-]?key|token|secret|password|passwd|authorization|credential)"
            r"([\"'\s]*[:=][\"'\s]*)([^\s\"',}]+)",
            re.IGNORECASE,
        ),
        r"\1\2[redacted]",
    ),
    (re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"), "[redacted-jwt]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[redacted-email]"),
]


def redact_text(value):
    if not isinstance(value, str):
        return value
    for pattern, replacement in _VALUE_PATTERNS:
        value = pattern.sub(replacement, value)
    return value


def _clean_attr(key, value):
    key_l = key.lower()
    if any(part in key_l for part in _DROP_KEY_PARTS):
        return None
    if _SENSITIVE_KEY.search(key_l):
        return "[redacted]"
    if isinstance(value, str):
        if key_l in _URL_KEYS and "?" in value:
            value = value.split("?", 1)[0] + "?[redacted-query]"
        else:
            value = redact_text(value)
    return value


def _clean_attrs(attrs):
    if not attrs:
        return attrs
    cleaned = {}
    for key, value in attrs.items():
        value = _clean_attr(key, value)
        if value is not None:
            cleaned[key] = value
    return cleaned


class RedactingSpanProcessor(SpanProcessor):
    """Copies each ended span with sensitive attributes and payloads removed."""

    def __init__(self, delegate: SpanExporter):
        self._delegate = BatchSpanProcessor(delegate)

    def on_start(self, span, parent_context=None):
        self._delegate.on_start(span, parent_context)

    def on_end(self, span: ReadableSpan):
        self._delegate.on_end(
            ReadableSpan(
                name=span.name,
                context=span.context,
                parent=span.parent,
                resource=span.resource,
                attributes=_clean_attrs(span.attributes),
                events=tuple(
                    type(event)(
                        name=event.name,
                        attributes=_clean_attrs(event.attributes),
                        timestamp=event.timestamp,
                    )
                    for event in span.events
                ),
                links=tuple(
                    Link(context=link.context, attributes=_clean_attrs(link.attributes))
                    for link in span.links
                ),
                kind=span.kind,
                instrumentation_info=span.instrumentation_info,
                status=span.status,
                start_time=span.start_time,
                end_time=span.end_time,
                instrumentation_scope=span.instrumentation_scope,
            )
        )

    def shutdown(self):
        self._delegate.shutdown()

    def force_flush(self, timeout_millis: int = 30000):
        return self._delegate.force_flush(timeout_millis)


class RedactingLogFilter(logging.Filter):
    """Rewrites credential-shaped strings out of log records before export, and
    copies the injected OTel trace context into plain attributes — Alloy does
    not promote the first-class trace fields, so without this Loki entries
    cannot be correlated back to their Tempo trace."""

    def filter(self, record):
        # Never break logging because of redaction.
        with suppress(Exception):
            record.msg = redact_text(record.msg)
            if isinstance(record.args, dict):
                record.args = {
                    k: redact_text(v) if isinstance(v, str) else v for k, v in record.args.items()
                }
            elif isinstance(record.args, (tuple, list)):
                record.args = type(record.args)(
                    redact_text(a) if isinstance(a, str) else a for a in record.args
                )
            if getattr(record, "otelTraceID", None):
                record.trace_id = record.otelTraceID
                record.span_id = getattr(record, "otelSpanID", "")
        return True


def current_trace_id() -> str | None:
    """32-hex trace ID of the active span: paste it into Grafana → Tempo."""
    sc = trace.get_current_span().get_span_context()
    return f"{sc.trace_id:032x}" if sc.is_valid else None


class ConsoleFormatter(logging.Formatter):
    """`12:01:02 ERROR   [<trace_id>] app.x: message` — same ID as Tempo/Loki."""

    def formatMessage(self, record):
        tid = current_trace_id() or "-"
        stamp = self.formatTime(record, "%H:%M:%S")
        return f"{stamp} {record.levelname:<7} [{tid}] {record.name}: {record.message}"


class _DropUvicornAppErrors(logging.Filter):
    """The 500 handler already logged this exception with its trace context;
    uvicorn's copy (logged after the span ended) would only duplicate it in Loki."""

    def filter(self, record):
        return not (
            record.name == "uvicorn.error" and record.msg == "Exception in ASGI application"
        )


def configure_logging():
    """App loggers to stdout at INFO. Without this only WARNING+ ever reached the
    terminal (uvicorn configures its own loggers, never the root)."""
    root = logging.getLogger()
    if root.level == logging.NOTSET or root.level > logging.INFO:
        root.setLevel(logging.INFO)
    if not any(isinstance(h.formatter, ConsoleFormatter) for h in root.handlers):
        console = logging.StreamHandler()
        console.setFormatter(ConsoleFormatter())
        console.addFilter(RedactingLogFilter())
        root.addHandler(console)


access_log = logging.getLogger("kelma.access")
_QUIET_PATHS = {"/api/v1/health"}


async def log_requests(request, call_next):
    """One line per request: route template, status, duration, who and why.
    Error handlers put the failure reason in `request.state.error`."""
    start = time.perf_counter()
    status = 500  # call_next raising means an unhandled exception
    try:
        response = await call_next(request)
        status = response.status_code
        if tid := current_trace_id():
            response.headers["X-Trace-Id"] = tid
        return response
    finally:
        if request.url.path not in _QUIET_PATHS:
            # FastAPI 0.168 keeps route.path relative to its router: rebuild the
            # template (/api/v1/children/{child_id}) so Loki can group by route.
            route = request.url.path
            for name, value in request.scope.get("path_params", {}).items():
                route = route.replace(f"/{value}", f"/{{{name}}}", 1)
            fields = {
                "http_method": request.method,
                "http_route": route,
                "http_status": status,
                "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                "user_id": getattr(request.state, "user_id", None),
                "child_id": request.scope.get("path_params", {}).get("child_id"),
                "error": getattr(request.state, "error", None),
            }
            fields = {
                k: str(v) if k.endswith("_id") else v for k, v in fields.items() if v is not None
            }
            tail = " ".join(
                f"{k}={fields[k]}" for k in ("user_id", "child_id", "error") if k in fields
            )
            level = (
                logging.ERROR
                if status >= 500
                else logging.WARNING
                if status >= 400
                else logging.INFO
            )
            access_log.log(
                level,
                "%s %s -> %s in %sms %s",
                request.method,
                route,
                status,
                fields["duration_ms"],
                tail,
                extra=fields,
            )


def _otlp_endpoint(path: str) -> str:
    return f"{settings.OTEL_EXPORTER_OTLP_ENDPOINT.rstrip('/')}{path}"


def current_traceparent() -> str | None:
    """W3C traceparent of the active span, for cross-process correlation."""
    sc = trace.get_current_span().get_span_context()
    if not sc.is_valid:
        return None
    flags = "01" if sc.trace_flags & trace.TraceFlags.SAMPLED else "00"
    return f"00-{sc.trace_id:032x}-{sc.span_id:016x}-{flags}"


def remote_context(traceparent: str | None):
    """Context parenting new spans to a remote W3C traceparent (same trace ID)."""
    if not traceparent:
        return None
    try:
        parts = traceparent.strip().split("-")
        if len(parts) != 4 or parts[0] != "00":
            return None
        span_context = trace.SpanContext(
            trace_id=int(parts[1], 16),
            span_id=int(parts[2], 16),
            is_remote=True,
            # TraceFlags.SAMPLED is a plain int; the sampler needs a TraceFlags
            # instance (.sampled), or every run with a traceparent crashes.
            trace_flags=trace.TraceFlags(int(parts[3], 16) & trace.TraceFlags.SAMPLED),
        )
        return trace.set_span_in_context(trace.NonRecordingSpan(span_context))
    except Exception:  # noqa: BLE001 - malformed header must not break runs
        return None


def configure_otel(app=None):
    """Idempotent setup. Call once at startup, after the FastAPI app exists."""
    global _configured
    configure_logging()
    if _configured or not settings.OTEL_ENABLED or _sdk_disabled():
        return None
    _configured = True

    resource = Resource.create(
        {
            SERVICE_NAME: settings.OTEL_SERVICE_NAME,
            "service.version": "0.1.0",
            "deployment.environment": settings.APP_ENV,
        }
    )
    provider = TracerProvider(
        resource=resource,
        sampler=ParentBased(TraceIdRatioBased(settings.OTEL_TRACES_SAMPLER_ARG)),
    )
    provider.add_span_processor(
        RedactingSpanProcessor(OTLPSpanExporter(endpoint=_otlp_endpoint("/v1/traces"), timeout=5))
    )
    trace.set_tracer_provider(provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=_otlp_endpoint("/v1/logs"), timeout=5))
    )
    set_logger_provider(logger_provider)
    log_handler = LoggingHandler(level=logging.NOTSET, logger_provider=logger_provider)
    log_handler.addFilter(RedactingLogFilter())
    log_handler.addFilter(_DropUvicornAppErrors())
    root = logging.getLogger()
    root.addHandler(log_handler)
    for handler in root.handlers:
        handler.addFilter(RedactingLogFilter())
    # uvicorn loggers set propagate=False, so root handlers never see their
    # records — attach the OTLP handler to them directly. uvicorn.access is
    # left out: kelma.access (log_requests) carries route, duration and reason.
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).addHandler(log_handler)
    # enable_log_auto_instrumentation=False: the instrumentor would otherwise
    # attach its own LoggingHandler to the root logger and every propagated
    # record would be exported twice.
    LoggingInstrumentor().instrument(
        set_logging_format=False, enable_log_auto_instrumentation=False
    )

    HTTPXClientInstrumentor().instrument()
    from app.db.session import engine

    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)
    if app is not None:
        FastAPIInstrumentor.instrument_app(app, excluded_urls=r"^/api/v1/health$")
    try:
        from openinference.instrumentation.langchain import LangChainInstrumentor

        LangChainInstrumentor().instrument()
    except Exception as exc:  # noqa: BLE001 - agent spans are best-effort
        log.warning("OpenInference instrumentation unavailable (%s)", type(exc).__name__)
    return provider


def _sdk_disabled() -> bool:
    return os.environ.get("OTEL_SDK_DISABLED", "").lower() in {"true", "1"}
