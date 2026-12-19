"""Run the whole AI CI/CD pipeline locally, mirroring .github/workflows/ci-cd.yml.

Stages: change risk analysis, lint, tests, AI code review, build, staging
deploy, smoke test, AI canary analysis, promote or rollback, infra optimizer.
Results go to reports/pipeline_run.json, which the website's AI Pipeline page shows.

Usage:
  python ci/run_pipeline.py                     # normal run
  python ci/run_pipeline.py --simulate-regression 120   # inject latency, expect rollback
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPORTS, ROOT, log, write_json  # noqa: E402

PY = sys.executable
STAGING_PORT = 8100


def run(cmd, env=None, timeout=600):
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env, timeout=timeout)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out, round(time.time() - t0, 2)


def read(name):
    p = REPORTS / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulate-regression", type=float, default=0.0, help="Extra latency in ms injected into the canary")
    args = ap.parse_args()

    version = f"1.0.{int(time.time()) % 100000}"
    started = time.time()
    stages = []
    halted = False

    def stage(name, ai, fn):
        nonlocal halted
        if halted:
            stages.append({"name": name, "ai": ai, "status": "skipped", "durationSec": 0, "summary": "Skipped because an earlier stage failed."})
            log(f"== {name}: skipped")
            return
        log(f"== {name}")
        ok, summary, dur, output = fn()
        stages.append({"name": name, "ai": ai, "status": "passed" if ok else "failed", "durationSec": dur, "summary": summary})
        (REPORTS / "logs").mkdir(exist_ok=True)
        (REPORTS / "logs" / f"{len(stages):02d}_{name.replace(' ', '_').lower()}.log").write_text(output, encoding="utf-8")
        log(f"   {'PASS' if ok else 'FAIL'} ({dur}s) {summary}")
        if not ok:
            halted = True

    # 1 -------------------------------------------------------------
    def change_analysis():
        code, out, dur = run([PY, "ci/ai_change_analyzer.py"])
        r = read("change_analysis.json")
        return code == 0, f"Risk {r.get('riskProbability', 0):.0%} ({r.get('riskLevel')}) across {r.get('changedFiles')} files; {'full suite' if r.get('runFullSuite') else 'impacted tests only'}.", dur, out
    stage("Change risk analysis", True, change_analysis)

    # 2 -------------------------------------------------------------
    def lint():
        if not shutil.which("ruff"):
            return True, "Ruff not installed locally; lint deferred to CI.", 0, ""
        code, out, dur = run(["ruff", "check", "."])
        return code == 0, "Ruff lint and security rules passed." if code == 0 else "Lint errors found.", dur, out
    stage("Lint and static security", False, lint)

    # 3 -------------------------------------------------------------
    def tests():
        ca = read("change_analysis.json")
        selected = ca.get("selectedTests") or []
        if ca.get("features", {}).get("docs_only"):
            return True, "Documentation only change; tests skipped by AI test selection.", 0, ""
        cmd = [PY, "-m", "unittest", "-v", *selected] if selected else [PY, "-m", "unittest", "discover", "-s", "tests", "-v"]
        code, out, dur = run(cmd)
        ran = next((ln for ln in out.splitlines() if ln.startswith("Ran ")), "Ran 0 tests")
        return code == 0, f"{ran.replace('Ran ', '').split(' in ')[0]} passed in {len(selected) or 'all'} selected modules." if code == 0 else f"Test failures. {ran}", dur, out
    stage("Unit and integration tests", False, tests)

    # 4 -------------------------------------------------------------
    def review():
        code, out, dur = run([PY, "ci/ai_code_review.py", "--fail-on", "critical"])
        r = read("ai_review.json")
        c = r.get("counts", {})
        return code == 0, f"{r.get('engine')}: {c.get('critical', 0)} critical, {c.get('major', 0)} major, {c.get('minor', 0)} minor findings.", dur, out
    stage("AI code review", True, review)

    # 5 -------------------------------------------------------------
    def build():
        dist = ROOT / "dist"
        dist.mkdir(exist_ok=True)
        if shutil.which("docker"):
            code, out, dur = run(["docker", "build", "-t", f"ai-architecture-advisor:{version}", "--build-arg", f"APP_VERSION={version}", "."], timeout=900)
            return code == 0, f"Docker image ai-architecture-advisor:{version} built.", dur, out
        t0 = time.time()
        bundle = dist / f"advisor_{version}.zip"
        with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as z:
            for p in ["app.py", *map(str, ROOT.glob("backend/*.py")), *map(str, ROOT.glob("frontend/*"))]:
                pp = Path(p) if Path(p).is_absolute() else ROOT / p
                z.write(pp, pp.relative_to(ROOT).as_posix())
        size = bundle.stat().st_size // 1024
        return True, f"Docker not available locally, built release bundle {bundle.name} ({size} KB). CI builds the container image.", round(time.time() - t0, 2), ""
    stage("Build release artifact", False, build)

    # 6 -------------------------------------------------------------
    server = {"proc": None, "dir": None}

    def deploy():
        t0 = time.time()
        server["dir"] = tempfile.mkdtemp(prefix="advisor_staging_")
        env = dict(os.environ, ADVISOR_PORT=str(STAGING_PORT), ADVISOR_DATA_DIR=server["dir"], DEPLOY_ENV="staging", APP_VERSION=version, GIT_SHA="local")
        log_fh = open(REPORTS / "logs" / "staging_server.log", "w", encoding="utf-8")  # noqa: SIM115
        server["proc"] = subprocess.Popen([PY, "app.py"], cwd=ROOT, env=env, stdout=log_fh, stderr=subprocess.STDOUT)
        time.sleep(1.5)
        alive = server["proc"].poll() is None
        return alive, f"Staging instance v{version} started on port {STAGING_PORT} with an isolated database.", round(time.time() - t0, 2), ""
    stage("Deploy to staging", False, deploy)

    url = f"http://127.0.0.1:{STAGING_PORT}"

    # 7 -------------------------------------------------------------
    def smoke():
        code, out, dur = run([PY, "ci/smoke_test.py", "--url", url])
        r = read("smoke_test.json")
        n = sum(1 for s in r.get("steps", []) if s["pass"])
        return code == 0, f"{n} of {len(r.get('steps', []))} end to end user journey checks passed.", dur, out
    stage("Smoke test", False, smoke)

    # 8 -------------------------------------------------------------
    canary_verdict = {"v": None}

    def canary():
        cmd = [PY, "ci/canary_analyzer.py", "--url", url, "--probes", "120"]
        if args.simulate_regression:
            cmd += ["--inject-latency-ms", str(args.simulate_regression)]
        code, out, dur = run(cmd)
        r = read("canary_analysis.json")
        canary_verdict["v"] = r.get("verdict")
        c = r.get("canary", {})
        why = f" Reasons: {'; '.join(r.get('reasons', []))}." if r.get("reasons") else ""
        base = "compared with baseline" if r.get("baseline") else "first run, baseline recorded"
        return code == 0, f"Verdict {r.get('verdict')} ({base}); p50 {c.get('p50')} ms, p95 {c.get('p95')} ms, errors {c.get('errors')}.{why}", dur, out
    stage("AI canary analysis", True, canary)

    # 9 -------------------------------------------------------------
    rolled_back = halted and canary_verdict["v"] == "ROLLBACK"
    if rolled_back:
        stages.append({"name": "Automatic rollback", "ai": True, "status": "passed", "durationSec": 0.1,
                       "summary": "Candidate discarded; previous release keeps serving traffic."})
        log("== Automatic rollback: candidate discarded")
    else:
        stage("Promote to production", False, lambda: (True, f"v{version} promoted; canary baseline updated.", 0.1, ""))

    if server["proc"]:
        server["proc"].terminate()
        try:
            server["proc"].wait(timeout=5)
        except subprocess.TimeoutExpired:
            server["proc"].kill()
        shutil.rmtree(server["dir"], ignore_errors=True)

    # 10 ------------------------------------------------------------
    halted_before = halted
    halted = False  # optimizer always runs, like the nightly job

    def optimize():
        code, out, dur = run([PY, "ci/ai_infra_optimizer.py"])
        r = read("infra_recommendation.json")
        rec = r.get("recommended", {})
        return code == 0, f"Forecast peak {r.get('forecastPeakRpm')} rpm; recommend {rec.get('instance_count')} x {rec.get('instance_type')} at {rec.get('monthlyUsd')} USD per month.", dur, out
    stage("AI infra optimizer", True, optimize)

    # Insights ------------------------------------------------------
    ca, rv, cn, inf = read("change_analysis.json"), read("ai_review.json"), read("canary_analysis.json"), read("infra_recommendation.json")
    insights = []
    if ca:
        lvl = {"low": "good", "medium": "warn", "high": "bad"}[ca["riskLevel"]]
        drivers = ", ".join(d["feature"] for d in ca["topRiskDrivers"][:3])
        insights.append({"level": lvl, "title": f"Change risk {ca['riskProbability']:.0%}",
                         "detail": f"Logistic model trained on {ca['trainingSamples']} past builds ({ca['modelTrainingAccuracy']:.0%} accuracy). Strongest drivers: {drivers}."})
    if rv:
        c = rv["counts"]
        insights.append({"level": "bad" if c["critical"] else "warn" if c["major"] else "good", "title": "Code review",
                         "detail": f"{rv['engine']} reviewed {rv['filesReviewed']} files and found {c['critical']} critical, {c['major']} major and {c['minor']} minor issues."})
    if cn:
        insights.append({"level": "good" if cn["verdict"] == "PROMOTE" else "bad", "title": f"Canary verdict {cn['verdict']}",
                         "detail": "; ".join(f"{x['check']} {'ok' if x['pass'] else 'failed'}" for x in cn["checks"]) + "."})
    if inf:
        sav = inf.get("monthlySavingsUsd")
        insights.append({"level": "warn" if inf["rightSizingDrift"] else "good", "title": "Right sizing",
                         "detail": f"Holt Winters forecast (RMSE {inf['model']['rmse']} rpm) suggests {inf['recommended']['instance_count']} x {inf['recommended']['instance_type']} "
                                   f"with autoscaling {inf['recommended']['asg_min']} to {inf['recommended']['asg_max']}"
                                   + (f", saving {sav} USD per month versus the current fleet." if sav and sav > 0 else ".")})

    status = "failed" if halted_before and not rolled_back else ("rolled back" if rolled_back else "passed")
    result = {
        "available": True,
        "version": version,
        "status": "passed" if status == "passed" else "failed",
        "outcome": status,
        "startedAt": datetime.fromtimestamp(started).strftime("%Y/%m/%d %H:%M:%S"),
        "finishedAt": datetime.now().strftime("%Y/%m/%d %H:%M:%S"),
        "durationSec": round(time.time() - started, 1),
        "stages": stages,
        "insights": insights,
    }
    write_json("pipeline_run.json", result)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    write_json(f"logs/pipeline_run_{stamp}.json", result)
    log(f"\nPipeline {status.upper()} in {result['durationSec']}s; report at reports/pipeline_run.json")
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
