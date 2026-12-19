"""Post deploy end to end smoke test.

Exercises the real user journey against a deployed URL: health, sign up,
session check, recommendation, history, PDF export, logout and the
unauthenticated guard. Exit code 1 triggers automatic rollback in CI.

Usage: python ci/smoke_test.py --url http://staging:8000
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, log, write_json  # noqa: E402

sys.path.insert(0, str(ROOT))
from backend.kb_data import PRESET_SCENARIOS  # noqa: E402


class Session:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.cookie = ""

    def call(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                status, raw, headers = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as exc:
            status, raw, headers = exc.code, exc.read(), exc.headers
        sc = headers.get("Set-Cookie")
        if sc:
            self.cookie = sc.split(";", 1)[0]
        ctype = headers.get("Content-Type", "")
        return status, (json.loads(raw) if "json" in ctype else raw), ctype


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--retries", type=int, default=20)
    args = ap.parse_args()

    s = Session(args.url)
    for _attempt in range(args.retries):
        try:
            status, body, _ = s.call("GET", "/api/health")
            if status == 200:
                break
        except (urllib.error.URLError, ConnectionError):
            pass
        time.sleep(0.5)
    else:
        log("Service never became healthy")
        return 1

    email = f"smoke{int(time.time() * 1000)}@example.test"
    steps = []

    def check(name, cond, detail=""):
        steps.append({"step": name, "pass": bool(cond), "detail": detail})
        log(f"  [{'PASS' if cond else 'FAIL'}] {name} {detail}")

    status, body, _ = s.call("GET", "/api/health")
    check("Health endpoint", status == 200 and body.get("status") == "healthy", f"version {body.get('version')}")
    status, _, _ = s.call("GET", "/api/history")
    check("Unauthenticated access blocked", status == 401)
    status, body, _ = s.call("POST", "/api/auth/signup", {"fullName": "Smoke Bot", "email": email, "password": "SmokeTest2026"})
    check("Sign up creates session", status == 201 and bool(s.cookie))
    status, body, _ = s.call("GET", "/api/auth/me")
    check("Session resolves user", body.get("authenticated") is True)
    status, body, _ = s.call("POST", "/api/recommend", PRESET_SCENARIOS[0])
    top = body.get("report", {}).get("candidates", [{}])[0].get("styleName", "") if status == 200 else ""
    check("Recommendation generated", status == 200 and top == "Modular Monolith", top)
    rec_id = body.get("recId", "")
    status, body, _ = s.call("GET", "/api/history")
    check("History persisted", status == 200 and len(body.get("history", [])) == 1)
    status, body, ctype = s.call("GET", f"/api/export/{rec_id}?format=pdf")
    check("PDF export", status == 200 and ctype == "application/pdf" and body[:4] == b"%PDF")
    s.call("POST", "/api/auth/logout", {})
    status, body, _ = s.call("GET", "/api/auth/me")
    check("Logout ends session", body.get("authenticated") is False)

    passed = all(st["pass"] for st in steps)
    write_json("smoke_test.json", {"url": args.url, "passed": passed, "steps": steps})
    log(f"Smoke test {'PASSED' if passed else 'FAILED'} ({sum(st['pass'] for st in steps)}/{len(steps)})")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
