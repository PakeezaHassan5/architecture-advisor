"""AI code review for pull requests.

When OPENAI_API_KEY is set (the same pinned provider the app uses) the diff is
sent to the model with a structured review prompt and findings come back as
JSON. Without a key, or if the call fails, a deterministic static analyzer
runs the same categories of checks so the pipeline never blocks on the LLM.

Usage: python ci/ai_code_review.py [--base origin/main] [--fail-on critical]
Writes reports/ai_review.json and reports/ai_review.md (posted as a PR comment).
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPORTS, ROOT, changed_files, git, gh_output, log, write_json  # noqa: E402

MODEL = os.environ.get("AI_REVIEW_MODEL", "gpt-4o-2024-08-06")
MAX_DIFF_CHARS = 60_000

SYSTEM_PROMPT = (
    "You are a senior reviewer for a Python and vanilla JavaScript web app. Review the diff for "
    "correctness bugs, security issues (auth, injection, secrets, XSS), and broken project rules: "
    "all user visible UI text must contain no hyphen characters. Reply with JSON only: "
    '{"summary": str, "findings": [{"file": str, "line": int, "severity": "critical|major|minor", '
    '"title": str, "detail": str}]}. Report only real problems.'
)

STATIC_RULES = [
    ("critical", "Hard coded secret", re.compile(r"(api[_]?key|secret|password)\s*=\s*['\"][^'\"]{8,}['\"]", re.I), (".py", ".js")),
    ("critical", "Dynamic code execution", re.compile(r"\b(eval|exec)\s*\("), (".py", ".js")),
    ("critical", "SQL built with string formatting", re.compile(r"execute\(\s*f?['\"].*(\{|%s?\b).*['\"]\s*(%|\.format)"), (".py",)),
    ("major", "Shell injection risk", re.compile(r"shell\s*=\s*True"), (".py",)),
    ("major", "Unescaped HTML sink", re.compile(r"innerHTML\s*=\s*[^`'\"]*\+"), (".js",)),
    ("major", "Bare except swallows errors", re.compile(r"except\s*:\s*$"), (".py",)),
    ("minor", "Debug print left in code", re.compile(r"console\.log\("), (".js",)),
    ("minor", "Unresolved TODO", re.compile(r"\b(TODO|FIXME|XXX)\b"), (".py", ".js", ".html")),
]


def collect_diff(base: str, files):
    if base:
        diff = git("diff", f"{base}...HEAD", "--unified=3")
        if diff:
            return diff
    # Outside a git checkout: review full contents of the requested files
    chunks = []
    for f in files:
        p = ROOT / f
        if p.suffix in (".py", ".js", ".html") and p.is_file():
            body = p.read_text(encoding="utf-8", errors="ignore")
            chunks.append(f"+++ b/{f}\n" + "\n".join(f"+{ln}" for ln in body.splitlines()))
    return "\n".join(chunks)


def static_review(diff: str):
    findings = []
    current, line_no = None, 0
    for raw in diff.splitlines():
        if raw.startswith("+++ b/"):
            current, line_no = raw[6:], 0
            continue
        m = re.match(r"@@ .*\+(\d+)", raw)
        if m:
            line_no = int(m.group(1)) - 1
            continue
        if raw.startswith("-") or current is None:
            continue
        line_no += 1
        if not raw.startswith("+"):
            continue
        code = raw[1:]
        for sev, title, rx, exts in STATIC_RULES:
            if current.endswith(exts) and rx.search(code):
                findings.append({"file": current, "line": line_no, "severity": sev, "title": title, "detail": code.strip()[:160]})
        if current.endswith(".html"):
            text = re.sub(r"<[^>]+>", " ", code)
            if "-" in text and not re.search(r"&\w+;|\d-\d", text):
                findings.append({"file": current, "line": line_no, "severity": "major", "title": "Hyphen in visible UI text", "detail": text.strip()[:160]})
    return {"summary": f"Static analyzer reviewed the change and raised {len(findings)} finding(s).", "findings": findings}


def llm_review(diff: str):
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        return None
    body = {
        "model": MODEL,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": diff[:MAX_DIFF_CHARS]},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            content = json.loads(resp.read())["choices"][0]["message"]["content"]
        data = json.loads(content)
        data.setdefault("findings", [])
        return data
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
        log(f"LLM review unavailable ({exc.__class__.__name__}); using static analyzer.")
        return None


def to_markdown(result, engine):
    icon = {"critical": "🔴", "major": "🟠", "minor": "🟡"}
    lines = [f"## 🤖 AI Code Review ({engine})", "", result.get("summary", ""), ""]
    if not result["findings"]:
        lines.append("No issues found. ✅")
    else:
        lines += ["| Severity | Location | Finding |", "|---|---|---|"]
        for f in sorted(result["findings"], key=lambda x: ["critical", "major", "minor"].index(x.get("severity", "minor"))):
            detail = str(f.get("detail", "")).replace("|", "\\|")
            lines.append(f"| {icon.get(f['severity'], '')} {f['severity']} | `{f['file']}:{f.get('line', 0)}` | **{f['title']}**: {detail} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="")
    ap.add_argument("--files", nargs="*")
    ap.add_argument("--fail-on", choices=["critical", "major", "never"], default="critical")
    args = ap.parse_args()

    files = args.files or changed_files(args.base)
    files = [f for f in files if not f.startswith(("ci/", "tests/"))]  # review product code
    diff = collect_diff(args.base, files)
    result = llm_review(diff)
    engine = f"LLM {MODEL}" if result else "static analyzer"
    if result is None:
        result = static_review(diff)

    counts = {s: sum(1 for f in result["findings"] if f.get("severity") == s) for s in ("critical", "major", "minor")}
    result.update({"engine": engine, "counts": counts, "filesReviewed": len(files)})
    write_json("ai_review.json", result)
    (REPORTS / "ai_review.md").write_text(to_markdown(result, engine), encoding="utf-8")
    gh_output(critical=counts["critical"], major=counts["major"])

    log(f"Engine: {engine}; files reviewed: {len(files)}")
    log(f"Findings: {counts['critical']} critical, {counts['major']} major, {counts['minor']} minor")
    for f in result["findings"][:10]:
        log(f"  [{f['severity']}] {f['file']}:{f.get('line', 0)} {f['title']}")

    blocking = {"critical": counts["critical"], "major": counts["critical"] + counts["major"], "never": 0}[args.fail_on]
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
