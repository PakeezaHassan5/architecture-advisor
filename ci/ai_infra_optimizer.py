"""AI infrastructure optimizer: forecast load and right size compute.

1. Loads daily peak traffic (ci/data/traffic_history.csv, appended by
   production monitoring) and live /api/metrics if a URL is given.
2. Fits an additive Holt Winters model (level, trend, weekly seasonality) with a
   small grid search over smoothing parameters, then forecasts 14 days ahead.
3. Converts forecast peak requests per minute into required vCPUs using the
   measured service time from the latest canary run (utilisation target 60%).
4. Picks the cheapest instance type and autoscaling range that meets demand,
   compares with infra/terraform/terraform.tfvars and flags right sizing drift.

Usage: python ci/ai_infra_optimizer.py [--url http://prod:8000]
Writes reports/infra_recommendation.json and reports/ai_recommended.tfvars.json
"""

import argparse
import csv
import json
import math
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPORTS, ROOT, gh_output, log, write_json  # noqa: E402

SEASON = 7
HORIZON = 14
TARGET_UTIL = 0.60
HEADROOM = 1.30
HA_MIN_INSTANCES = 2  # never fewer than two instances across zones in production

# On demand Linux prices, USD per hour (AWS us east 1 list price)
CATALOG = [
    {"type": "t3.micro", "vcpu": 2, "memGb": 1, "usdHour": 0.0104},
    {"type": "t3.small", "vcpu": 2, "memGb": 2, "usdHour": 0.0208},
    {"type": "t3.medium", "vcpu": 2, "memGb": 4, "usdHour": 0.0416},
    {"type": "t3.large", "vcpu": 2, "memGb": 8, "usdHour": 0.0832},
    {"type": "c6i.large", "vcpu": 2, "memGb": 4, "usdHour": 0.085},
    {"type": "c6i.xlarge", "vcpu": 4, "memGb": 8, "usdHour": 0.17},
]
BURST_FACTOR = {"t3": 0.4}  # burstable baseline share of a vCPU


def holt_winters(series, alpha, beta, gamma, horizon):
    level = sum(series[:SEASON]) / SEASON
    trend = (sum(series[SEASON:2 * SEASON]) - sum(series[:SEASON])) / SEASON ** 2
    season = [series[i] - level for i in range(SEASON)]
    fitted, sse = [], 0.0
    for t, y in enumerate(series):
        s = season[t % SEASON]
        pred = level + trend + s
        if t >= SEASON:
            sse += (y - pred) ** 2
        fitted.append(pred)
        last_level = level
        level = alpha * (y - s) + (1 - alpha) * (level + trend)
        trend = beta * (level - last_level) + (1 - beta) * trend
        season[t % SEASON] = gamma * (y - level) + (1 - gamma) * s
    n = len(series)
    forecast = [level + (h + 1) * trend + season[(n + h) % SEASON] for h in range(horizon)]
    rmse = math.sqrt(sse / max(n - SEASON, 1))
    return forecast, rmse


def fit_best(series):
    best = None
    grid = [0.1, 0.3, 0.5, 0.7, 0.9]
    for a in grid:
        for b in (0.05, 0.1, 0.2, 0.3):
            for g in (0.1, 0.3, 0.5):
                fc, rmse = holt_winters(series, a, b, g, HORIZON)
                if best is None or rmse < best[1]:
                    best = (fc, rmse, {"alpha": a, "beta": b, "gamma": g})
    return best


def effective_vcpu(item):
    family = item["type"].split(".")[0]
    return item["vcpu"] * BURST_FACTOR.get(family, 1.0)


def current_tfvars():
    path = ROOT / "infra" / "terraform" / "terraform.tfvars"
    vals = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r'\s*(\w+)\s*=\s*"?([^"#]+?)"?\s*(#.*)?$', line)
            if m:
                vals[m.group(1)] = m.group(2).strip()
    return vals


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    args = ap.parse_args()

    with (ROOT / "ci" / "data" / "traffic_history.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    series = [float(r["peak_rpm"]) for r in rows]

    live_rpm = None
    if args.url:
        try:
            with urllib.request.urlopen(args.url.rstrip("/") + "/api/metrics", timeout=5) as resp:
                live_rpm = json.loads(resp.read())["requestsPerMinute"]
        except Exception as exc:  # live metrics are optional
            log(f"Live metrics unavailable: {exc.__class__.__name__}")

    forecast, rmse, params = fit_best(series)
    peak_forecast = max(forecast)
    upper = peak_forecast + 1.96 * rmse  # 95% band

    # Service time per request from the canary run (ms); recommendation is CPU bound
    canary = REPORTS / "canary_analysis.json"
    service_ms = 25.0
    if canary.is_file():
        service_ms = max(json.loads(canary.read_text(encoding="utf-8"))["canary"]["mean"], 1.0)
    # API heavy endpoints cost more than probes: weight by 4x
    cpu_seconds_per_min = upper * HEADROOM * (service_ms * 4 / 1000.0)
    required_vcpu = cpu_seconds_per_min / 60.0 / TARGET_UTIL

    options = []
    for item in CATALOG:
        eff = effective_vcpu(item)
        count = max(HA_MIN_INSTANCES, math.ceil(required_vcpu / eff))
        if item["memGb"] < 1:
            continue
        options.append({**item, "instances": count, "monthlyUsd": round(count * item["usdHour"] * 730, 2), "effectiveVcpu": eff})
    best = min(options, key=lambda o: (o["monthlyUsd"], -o["memGb"]))
    min_instances = max(HA_MIN_INSTANCES, math.ceil(min(forecast) * HEADROOM * (service_ms * 4 / 1000.0) / 60.0 / TARGET_UTIL / best["effectiveVcpu"]))
    max_instances = max(best["instances"] + 1, min_instances + 1)

    current = current_tfvars()
    cur_type = current.get("instance_type", "unknown")
    cur_count = int(current.get("instance_count", "1") or 1)
    cur_price = next((c["usdHour"] for c in CATALOG if c["type"] == cur_type), None)
    cur_monthly = round(cur_price * cur_count * 730, 2) if cur_price else None
    drift = cur_type != best["type"] or cur_count != best["instances"]

    rec = {
        "historyDays": len(series),
        "liveRequestsPerMinute": live_rpm,
        "model": {"type": "Holt Winters additive, weekly season", **params, "rmse": round(rmse, 2)},
        "forecastPeakRpm": round(peak_forecast, 1),
        "forecastUpper95Rpm": round(upper, 1),
        "forecast": [round(v, 1) for v in forecast],
        "serviceTimeMs": round(service_ms, 2),
        "requiredVcpu": round(required_vcpu, 3),
        "recommended": {"instance_type": best["type"], "instance_count": best["instances"], "asg_min": min_instances, "asg_max": max_instances, "monthlyUsd": best["monthlyUsd"]},
        "current": {"instance_type": cur_type, "instance_count": cur_count, "monthlyUsd": cur_monthly},
        "rightSizingDrift": drift,
        "monthlySavingsUsd": round(cur_monthly - best["monthlyUsd"], 2) if cur_monthly is not None else None,
        "alternatives": sorted(options, key=lambda o: o["monthlyUsd"])[:4],
    }
    write_json("infra_recommendation.json", rec)
    write_json("ai_recommended.tfvars.json", {k: v for k, v in rec["recommended"].items() if k != "monthlyUsd"})
    gh_output(drift=str(drift).lower(), instance_type=best["type"])

    log(f"History {len(series)} days; Holt Winters {params} RMSE {rmse:.1f} rpm")
    log(f"14 day forecast peak {peak_forecast:.0f} rpm (95% upper {upper:.0f}); service time {service_ms:.1f} ms")
    log(f"Required capacity {required_vcpu:.3f} vCPU at {TARGET_UTIL:.0%} target utilisation")
    log(f"Recommend {best['instances']} x {best['type']} (ASG {min_instances} to {max_instances}) at ${best['monthlyUsd']}/month")
    log(f"Current {cur_count} x {cur_type} at ${cur_monthly}/month; drift={drift}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
