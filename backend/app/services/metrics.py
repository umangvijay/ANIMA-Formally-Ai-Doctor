"""Minimal Prometheus-format metrics — request counters, error rates and
latency summaries, scraped at /metrics by Prometheus; grafana dashboard ships
in the monitoring compose profile."""
from __future__ import annotations

import threading
import time
from collections import defaultdict

_lock = threading.Lock()
_requests: dict[str, int] = defaultdict(int)
_errors: dict[str, int] = defaultdict(int)
_latency_sum = 0.0
_latency_count = 0
_started = time.time()


def observe(method: str, path: str, status: int, duration_s: float) -> None:
    global _latency_sum, _latency_count
    route = _normalize(path)
    with _lock:
        _requests[f'method="{method}",route="{route}",status="{status}"'] += 1
        if status >= 500:
            _errors[f'method="{method}",route="{route}"'] += 1
        _latency_sum += duration_s
        _latency_count += 1


def _normalize(path: str) -> str:
    for prefix in ("/api/auth", "/api/chat", "/api/reports", "/api/knowledge",
                   "/api/system", "/api/content", "/api/admin", "/api/demo",
                   "/api/feedback", "/api/billing", "/api/health", "/metrics"):
        if path.startswith(prefix):
            return prefix
    return "other"


def render() -> str:
    with _lock:
        lines = [
            "# HELP auscula_uptime_seconds Process uptime in seconds",
            "# TYPE auscula_uptime_seconds gauge",
            f"auscula_uptime_seconds {time.time() - _started:.0f}",
            "# HELP auscula_requests_total HTTP requests by method/route/status",
            "# TYPE auscula_requests_total counter",
        ]
        for label, n in sorted(_requests.items()):
            lines.append(f"auscula_requests_total{{{label}}} {n}")
        lines += [
            "# HELP auscula_errors_total HTTP 5xx by method/route",
            "# TYPE auscula_errors_total counter",
        ]
        for label, n in sorted(_errors.items()):
            lines.append(f"auscula_errors_total{{{label}}} {n}")
        lines += [
            "# HELP auscula_request_latency_mean_seconds Mean request latency",
            "# TYPE auscula_request_latency_mean_seconds gauge",
            f"auscula_request_latency_mean_seconds {_latency_sum / max(1, _latency_count):.4f}",
        ]
        return "\n".join(lines) + "\n"
