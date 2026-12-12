#!/usr/bin/env python3
"""Connectivity check for the Grafana LGTM stack in this folder.

Verifies the compose service is up, Grafana answers, all three datasources
(Loki, Tempo, Prometheus/Mimir) respond through the Grafana API — the same
path the Grafana MCP server uses — and the OTLP ports accept connections.

Usage:
    python connection.py                # health + datasource checks
    python connection.py --emit-test    # also send a test trace + log via OTLP

Env:
    GRAFANA_URL                 default http://localhost:3030
    GRAFANA_SERVICE_ACCOUNT_TOKEN  service-account token (Viewer is enough)
    GRAFANA_ADMIN_USER/PASSWORD  fallback basic auth, default admin/admin
"""

import json
import os
import socket
import sys
import urllib.error
import urllib.request

GRAFANA_URL = os.environ.get("GRAFANA_URL", "http://localhost:3030").rstrip("/")
BASIC = (
    os.environ.get("GRAFANA_ADMIN_USER", "admin")
    + ":"
    + os.environ.get("GRAFANA_ADMIN_PASSWORD", "admin")
)
TOKEN = os.environ.get("GRAFANA_SERVICE_ACCOUNT_TOKEN", "")
OTLP_HTTP = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318").rstrip("/")

results = []


def report(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"  [{'OK' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def request(method, url, body=None, timeout=8):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    else:
        import base64

        req.add_header("Authorization", "Basic " + base64.b64encode(BASIC.encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:200]}
    except Exception as e:
        return 0, {"error": str(e)}


def port_open(host, port, timeout=3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def main():
    emit_test = "--emit-test" in sys.argv
    print(f"Grafana LGTM check → {GRAFANA_URL}\n")

    # 1. Grafana API
    status, health = request("GET", f"{GRAFANA_URL}/api/health")
    report("grafana /api/health", status == 200, health.get("database", health))

    # 2. Auth identity (token or basic)
    status, user = request("GET", f"{GRAFANA_URL}/api/user")
    report("grafana auth", status == 200, user.get("login", user.get("error", status)))

    # 3. Datasources
    status, ds = request("GET", f"{GRAFANA_URL}/api/datasources")
    by_type = {d["type"]: d["uid"] for d in ds} if status == 200 else {}
    report("datasources", status == 200 and {"loki", "tempo", "prometheus"} <= set(by_type), ", ".join(sorted(by_type)))

    # 4. Loki: label names through the datasource proxy (same path MCP uses)
    if "loki" in by_type:
        status, labels = request(
            "GET", f"{GRAFANA_URL}/api/datasources/proxy/uid/{by_type['loki']}/loki/api/v1/labels"
        )
        ok = status == 200 and "data" in labels
        report("loki labels", ok, f"{len(labels.get('data', []))} labels" if ok else labels)

    # 5. Tempo: trace search (empty result is fine — proves the API answers)
    if "tempo" in by_type:
        status, _ = request(
            "GET",
            f"{GRAFANA_URL}/api/datasources/proxy/uid/{by_type['tempo']}"
            "/api/search?limit=1",
        )
        report("tempo search", status == 200, f"HTTP {status}")

    # 6. Prometheus/Mimir: instant query
    if "prometheus" in by_type:
        status, metrics = request(
            "GET",
            f"{GRAFANA_URL}/api/datasources/proxy/uid/{by_type['prometheus']}"
            "/api/v1/query?query=up",
        )
        ok = status == 200 and metrics.get("status") == "success"
        report("mimir query", ok, f"{len(metrics.get('data', {}).get('result', []))} series" if ok else metrics)

    # 7. OTLP ports
    for port, name in ((4317, "otlp/grpc"), (4318, "otlp/http")):
        report(f"port {port} ({name})", port_open("localhost", port))

    # 8. Optional end-to-end emit
    if emit_test:
        emit_test_signals()

    failed = [n for n, ok, _ in results if not ok]
    print()
    if failed:
        print(f"FAILED: {', '.join(failed)}")
        sys.exit(1)
    print("All checks passed.")


def emit_test_signals():
    """Send one trace + one log through OTLP/HTTP; they should appear in ~10s."""
    import time
    import uuid

    trace_id = uuid.uuid4().hex
    span_id = uuid.uuid4().hex[:16]
    now = int(time.time() * 1e9)
    attrs = lambda k, v: {"key": k, "value": {"stringValue": v}}  # noqa: E731

    trace_payload = {
        "resourceSpans": [
            {
                "resource": {"attributes": [attrs("service.name", "connection.py")]},
                "scopeSpans": [
                    {
                        "scope": {"name": "connection.py"},
                        "spans": [
                            {
                                "traceId": trace_id,
                                "spanId": span_id,
                                "name": "connection.test",
                                "kind": 1,
                                "startTimeUnixNano": str(now - 50_000_000),
                                "endTimeUnixNano": str(now),
                                "attributes": [attrs("test.marker", "connection.py")],
                                "status": {"code": 1},
                            }
                        ],
                    }
                ],
            }
        ]
    }
    log_payload = {
        "resourceLogs": [
            {
                "resource": {"attributes": [attrs("service.name", "connection.py")]},
                "scopeLogs": [
                    {
                        "scope": {"name": "connection.py"},
                        "logRecords": [
                            {
                                "timeUnixNano": str(now),
                                "severityNumber": 9,
                                "severityText": "INFO",
                                "body": {"stringValue": "connection.py test log"},
                                "traceId": trace_id,
                                "spanId": span_id,
                            }
                        ],
                    }
                ],
            }
        ]
    }
    for path, payload in (("/v1/traces", trace_payload), ("/v1/logs", log_payload)):
        req = urllib.request.Request(
            OTLP_HTTP + path, data=json.dumps(payload).encode(), method="POST"
        )
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                report(f"otlp {path}", resp.status in (200, 202), f"HTTP {resp.status}")
        except Exception as e:
            report(f"otlp {path}", False, str(e))
    print(f"  trace_id={trace_id} — query Tempo for 'connection.test' in ~10s")


if __name__ == "__main__":
    main()
