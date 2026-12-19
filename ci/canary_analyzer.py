"""AI canary analysis: decide PROMOTE or ROLLBACK for a fresh deployment.

The analyzer probes the candidate deployment, then compares its latency and
error behaviour against the last known good baseline using:

* Mann Whitney U test (non parametric) to detect a statistically significant
  latency regression, combined with an effect size threshold;
* a two proportion z test on error rates;
* EWMA control limits to flag latency spikes inside the probe window;
* hard SLO gates (p95 latency, error rate).

A promoted run becomes the new baseline. Exit code 1 means ROLLBACK.

Usage: python ci/canary_analyzer.py --url http://staging:8000 [--probes 60]
"""

import argparse
import json
import math
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPORTS, gh_output, log, write_json  # noqa: E402

ENDPOINTS = ["/api/health", "/api/kb", "/api/presets", "/api/metrics", "/"]
BASELINE = REPORTS / "baseline_metrics.json"
HISTORY = REPORTS / "metrics_history.jsonl"


def probe(url: str, n: int):
    latencies, errors = [], 0
    for i in range(n):
        path = ENDPOINTS[i % len(ENDPOINTS)]
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(url.rstrip("/") + path, timeout=5) as resp:
                resp.read()
                ok = resp.status < 500
        except urllib.error.HTTPError as exc:
            ok = exc.code < 500
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            ok = False
        latencies.append((time.perf_counter() - t0) * 1000.0)
        errors += 0 if ok else 1
    return latencies, errors


def pct(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


def mann_whitney_u(a, b):
    """One sided test that b (canary) is slower than a (baseline). Returns (U, p value)."""
    combined = sorted([(v, 0) for v in a] + [(v, 1) for v in b])
    ranks = [0.0] * len(combined)
    i = 0
    while i < len(combined):
        j = i
        while j + 1 < len(combined) and combined[j + 1][0] == combined[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1
        i = j + 1
    r_b = sum(r for r, (_, g) in zip(ranks, combined) if g == 1)
    n1, n2 = len(a), len(b)
    u_b = r_b - n2 * (n2 + 1) / 2
    mu = n1 * n2 / 2
    sigma = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    z = (u_b - mu) / sigma if sigma else 0.0
    p = 0.5 * math.erfc(z / math.sqrt(2))
    return u_b, p


def two_proportion_p(e1, n1, e2, n2):
    p_pool = (e1 + e2) / (n1 + n2)
    se = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2)) if 0 < p_pool < 1 else 0
    if se == 0:
        return 1.0
    z = (e2 / n2 - e1 / n1) / se
    return 0.5 * math.erfc(z / math.sqrt(2))


def ewma_spikes(values, alpha=0.3, k=3.0):
    if len(values) < 5:
        return 0
    mean = statistics.mean(values[:5])
    sd = statistics.pstdev(values[:5]) or 1.0
    ewma, spikes = mean, 0
    for v in values[5:]:
        limit = ewma + k * sd
        if v > limit:
            spikes += 1
        ewma = alpha * v + (1 - alpha) * ewma
        sd = math.sqrt(alpha * (v - ewma) ** 2 + (1 - alpha) * sd ** 2)
    return spikes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--probes", type=int, default=60)
    ap.add_argument("--slo-p95-ms", type=float, default=300.0)
    ap.add_argument("--slo-error-rate", type=float, default=0.01)
    ap.add_argument("--max-regression", type=float, default=0.25, help="Relative median slowdown allowed")
    ap.add_argument("--inject-latency-ms", type=float, default=0.0, help="Simulate a slow release (demo only)")
    args = ap.parse_args()

    # Warm up connection pools and caches so the first probes do not skew results
    probe(args.url, 5)
    lat, errs = probe(args.url, args.probes)
    if args.inject_latency_ms:
        lat = [v + args.inject_latency_ms for v in lat]

    canary = {
        "p50": round(pct(lat, 50), 2),
        "p95": round(pct(lat, 95), 2),
        "mean": round(statistics.mean(lat), 2),
        "errorRate": round(errs / len(lat), 4),
        "samples": lat,
        "errors": errs,
    }

    reasons, checks = [], []
    baseline = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None

    if canary["p95"] > args.slo_p95_ms:
        reasons.append(f"p95 latency {canary['p95']} ms breaches SLO {args.slo_p95_ms} ms")
    checks.append({"check": "SLO p95 latency", "value": canary["p95"], "limit": args.slo_p95_ms, "pass": canary["p95"] <= args.slo_p95_ms})
    if canary["errorRate"] > args.slo_error_rate:
        reasons.append(f"error rate {canary['errorRate']:.2%} breaches SLO {args.slo_error_rate:.2%}")
    checks.append({"check": "SLO error rate", "value": canary["errorRate"], "limit": args.slo_error_rate, "pass": canary["errorRate"] <= args.slo_error_rate})

    spikes = ewma_spikes(lat)
    spike_ratio = spikes / max(len(lat), 1)
    checks.append({"check": "EWMA latency spikes", "value": spikes, "limit": "10% of probes", "pass": spike_ratio <= 0.10})
    if spike_ratio > 0.10:
        reasons.append(f"{spikes} latency spikes above EWMA control limit")

    if baseline:
        _, p_lat = mann_whitney_u(baseline["samples"], lat)
        regression = (canary["p50"] - baseline["p50"]) / max(baseline["p50"], 0.01)
        significant = p_lat < 0.01 and regression > args.max_regression
        checks.append({
            "check": "Latency regression vs baseline (Mann Whitney U)",
            "value": f"median {regression:+.0%}, p={p_lat:.4f}",
            "limit": f"p<0.01 and >{args.max_regression:.0%}",
            "pass": not significant,
        })
        if significant:
            reasons.append(f"median latency regressed {regression:+.0%} vs baseline (p={p_lat:.4f})")
        p_err = two_proportion_p(baseline["errors"], len(baseline["samples"]), errs, len(lat))
        err_bad = p_err < 0.05 and canary["errorRate"] > baseline["errorRate"]
        checks.append({"check": "Error rate vs baseline (z test)", "value": f"p={p_err:.4f}", "limit": "p<0.05", "pass": not err_bad})
        if err_bad:
            reasons.append("error rate significantly higher than baseline")

    verdict = "ROLLBACK" if reasons else "PROMOTE"
    confidence = 1.0 - (min(1.0, len(reasons) * 0.2) if verdict == "PROMOTE" else 0.0)
    if verdict == "PROMOTE":
        BASELINE.write_text(json.dumps({**canary, "recordedAt": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")

    with HISTORY.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "p50": canary["p50"], "p95": canary["p95"], "errorRate": canary["errorRate"]}) + "\n")

    report = {
        "verdict": verdict,
        "confidence": round(confidence, 2),
        "reasons": reasons,
        "checks": checks,
        "canary": {k: v for k, v in canary.items() if k != "samples"},
        "baseline": {k: v for k, v in (baseline or {}).items() if k != "samples"} or None,
    }
    write_json("canary_analysis.json", report)
    gh_output(verdict=verdict)

    log(f"Canary p50 {canary['p50']} ms, p95 {canary['p95']} ms, errors {errs}/{len(lat)}")
    for c in checks:
        log(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['check']}: {c['value']} (limit {c['limit']})")
    log(f"Verdict: {verdict}" + (f" because {'; '.join(reasons)}" if reasons else ""))
    return 0 if verdict == "PROMOTE" else 1


if __name__ == "__main__":
    sys.exit(main())
