"""Shared helpers for the AI CI/CD scripts (stdlib only so they run on any runner)."""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, List, Optional

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

SOURCE_GLOBS = ["app.py", "backend/*.py", "frontend/*", "tests/*.py", "ci/*.py", "infra/**/*", ".github/workflows/*", "Dockerfile"]


def git(*args: str) -> Optional[str]:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def changed_files(base: str = "") -> List[str]:
    """Files changed versus base ref; falls back to every source file outside a git checkout."""
    if base:
        out = git("diff", "--name-only", f"{base}...HEAD")
        if out is not None:
            return [line for line in out.splitlines() if line.strip()]
    out = git("status", "--porcelain")
    if out:
        return [line[3:].strip() for line in out.splitlines() if line.strip()]
    files = set()
    for pattern in SOURCE_GLOBS:
        for p in ROOT.glob(pattern):
            if p.is_file() and "__pycache__" not in p.parts:
                files.add(p.relative_to(ROOT).as_posix())
    return sorted(files)


def line_count(rel: str) -> int:
    p = ROOT / rel
    try:
        return sum(1 for _ in p.open(encoding="utf-8", errors="ignore"))
    except OSError:
        return 0


def write_json(name: str, data: Any) -> Path:
    path = REPORTS / name
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def gh_output(**pairs: Any) -> None:
    """Expose values to later GitHub Actions steps when running in CI."""
    target = os.environ.get("GITHUB_OUTPUT")
    if not target:
        return
    with open(target, "a", encoding="utf-8") as fh:
        for k, v in pairs.items():
            fh.write(f"{k}={v}\n")


def log(msg: str) -> None:
    print(msg, flush=True)
    sys.stdout.flush()
