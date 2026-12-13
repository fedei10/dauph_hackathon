"""LangSmith traces for the personalization graph. Only allowlisted diagnostics leave the worker."""

import logging
from functools import lru_cache

from langchain_core.callbacks import BaseCallbackHandler
from langsmith import Client
from langsmith.run_trees import RunTree

from app.core.config import settings

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def client():
    return Client(
        api_key=settings.LANGSMITH_API_KEY.get_secret_value(),
        api_url=settings.LANGSMITH_ENDPOINT or None,
        workspace_id=settings.LANGSMITH_WORKSPACE_ID or None,
        omit_traced_runtime_info=True,
        timeout_ms=5000,
    )


def tracer(run_id):
    if not settings.LANGSMITH_TRACING or not settings.LANGSMITH_API_KEY:
        return None
    try:
        return GraphTrace(str(run_id), client())
    except Exception as exc:  # noqa: BLE001
        log.warning("LangSmith unavailable (%s)", type(exc).__name__)
        return None


def diagnostics(event):
    """No labels, prompts, provider bodies, URLs or private storage paths."""
    summary = {
        k: event[k]
        for k in (
            "node",
            "outcome",
            "seconds",
            "rate_limits",
            "retry_count",
            "fallback_reason",
            "run_id",
            "reason",
        )
        if k in event
    }
    for key in ("attempts", "images"):
        if key in event:
            summary[key] = [
                {
                    k: item[k]
                    for k in (
                        "transport",
                        "requested_model",
                        "served_model",
                        "model",
                        "provider",
                        "total_tokens",
                        "seconds",
                        "failure",
                        "error",
                        "status",
                        "outcome",
                    )
                    if k in item
                }
                for item in event[key]
            ]
    return summary


class GraphTrace(BaseCallbackHandler):
    """One root per graph invocation. Resumes share the same application thread ID."""

    run_inline = True

    def __init__(self, thread_id, sdk):
        self.sdk = sdk
        self.thread_id = thread_id
        self.spans = {}
        self.root = None

    def on_chain_start(
        self, serialized, inputs, *, run_id, parent_run_id=None, name=None, metadata=None, **kwargs
    ):
        # Never forward the LangGraph state or LangChain's unfiltered callback payload.
        extra = {"metadata": {"thread_id": self.thread_id, "workflow": "personalization"}}
        if parent_run_id is None:
            span = RunTree(
                id=run_id,
                name="personalization",
                inputs={},
                extra=extra,
                ls_client=self.sdk,
                project_name=settings.LANGSMITH_PROJECT,
            )
            self.root = span
            log.info("LangSmith run=%s trace=%s", self.thread_id, run_id)
        elif (
            self.root
            and parent_run_id == self.root.id
            and (metadata or {}).get("langgraph_node") == name
        ):
            span = self.root.create_child(name, run_id=run_id, inputs={}, extra=extra)
        else:
            return
        self.spans[run_id] = span
        span.post()

    def annotate(self, run_id, key, event):
        if span := self.spans.get(run_id):
            span.add_metadata({key: diagnostics(event)})

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        span = self.spans.pop(run_id, None)
        if not span:
            return
        data = outputs if isinstance(outputs, dict) else {}
        summary = {"repair_requested": bool(data.get("errors"))}
        draft = data.get("draft")
        if draft:
            for key in (
                "proposed_vocabulary",
                "reused_vocabulary",
                "stories",
                "exercises",
                "media_requirements",
            ):
                summary[key] = len(draft.get(key, []))
        if data.get("status") in ("failed", "completed", "rejected"):
            summary["status"] = data["status"]
        span.end(
            outputs=summary, error="validation_failed" if data.get("status") == "failed" else None
        )
        span.patch()

    def on_chain_error(self, error, *, run_id, **kwargs):
        if span := self.spans.pop(run_id, None):
            name = type(error).__name__
            if name in ("GraphInterrupt", "NodeInterrupt"):
                span.end(outputs={"waiting_for_review": True})
            else:
                span.end(error=name)
            span.patch()

    def flush(self):
        self.sdk.flush(timeout=10)
