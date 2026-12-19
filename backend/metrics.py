"""Runtime telemetry used by the AI canary analyzer and infra optimizer (NFR 11).

Collects request counts, error counts and a rolling latency window per route
group, exposed at /api/metrics in JSON and /metrics in Prometheus text format.
"""

import os
import threading
import time
from collections import deque
from typing import Any, Dict

APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")
GIT_SHA = os.environ.get("GIT_SHA", "local")
DEPLOY_ENV = os.environ.get("DEPLOY_ENV", "development")


def _percentile(values, pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 3)


class MetricsRegistry:
    def __init__(self, window: int = 500) -> None:
        self.started = time.time()
        self._lock = threading.Lock()
        self.total = 0
        self.errors_5xx = 0
        self.errors_4xx = 0
        self.latencies = deque(maxlen=window)
        self.by_route: Dict[str, int] = {}

    @staticmethod
    def route_group(path: str) -> str:
        if not path.startswith("/api/"):
            return "static"
        parts = path.split("/")
        return "/".join(parts[:3]) if len(parts) > 2 else path

    def observe(self, path: str, status: int, latency_ms: float) -> None:
        group = self.route_group(path)
        with self._lock:
            self.total += 1
            self.by_route[group] = self.by_route.get(group, 0) + 1
            if status >= 500:
                self.errors_5xx += 1
            elif status >= 400:
                self.errors_4xx += 1
            if group != "static":
                self.latencies.append(latency_ms)

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            lat = list(self.latencies)
            total = self.total
            e5 = self.errors_5xx
            e4 = self.errors_4xx
            routes = dict(self.by_route)
        uptime = time.time() - self.started
        return {
            "version": APP_VERSION,
            "gitSha": GIT_SHA,
            "environment": DEPLOY_ENV,
            "uptimeSeconds": round(uptime, 1),
            "requestsTotal": total,
            "requestsPerMinute": round(total / max(uptime / 60.0, 1 / 60.0), 2),
            "errors5xx": e5,
            "errors4xx": e4,
            "errorRate": round(e5 / total, 4) if total else 0.0,
            "latencyMs": {
                "p50": _percentile(lat, 50),
                "p95": _percentile(lat, 95),
                "p99": _percentile(lat, 99),
                "samples": len(lat),
            },
            "routes": routes,
        }

    def prometheus(self) -> str:
        s = self.snapshot()
        lines = [
            "# TYPE advisor_requests_total counter",
            f"advisor_requests_total {s['requestsTotal']}",
            "# TYPE advisor_errors_5xx_total counter",
            f"advisor_errors_5xx_total {s['errors5xx']}",
            "# TYPE advisor_latency_ms gauge",
            f'advisor_latency_ms{{quantile="0.5"}} {s["latencyMs"]["p50"]}',
            f'advisor_latency_ms{{quantile="0.95"}} {s["latencyMs"]["p95"]}',
            f'advisor_latency_ms{{quantile="0.99"}} {s["latencyMs"]["p99"]}',
            "# TYPE advisor_uptime_seconds gauge",
            f"advisor_uptime_seconds {s['uptimeSeconds']}",
        ]
        return "\n".join(lines) + "\n"


METRICS = MetricsRegistry()
