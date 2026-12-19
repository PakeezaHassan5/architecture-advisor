"""AI change risk scoring and test impact analysis.

1. Extracts features from the changed files of a commit or pull request.
2. Trains a small logistic regression model on the project's historical build
   outcomes (ci/data/change_history.csv) and predicts the failure probability.
3. Maps changed modules to the test modules that import them, so low risk
   changes run only impacted tests and high risk changes run everything.

Usage: python ci/ai_change_analyzer.py [--base origin/main]
"""

import argparse
import csv
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, changed_files, gh_output, line_count, log, write_json  # noqa: E402

FEATURES = ["n_files", "lines_k", "auth", "backend", "frontend", "infra", "tests", "docs_only"]
SENSITIVE = re.compile(r"(auth|security|data_tier|api_server|config)\.py$")


def extract_features(files):
    lines = sum(line_count(f) for f in files)
    has = lambda pred: 1.0 if any(pred(f) for f in files) else 0.0  # noqa: E731
    docs_only = 1.0 if files and all(f.endswith((".md", ".docx", ".txt")) for f in files) else 0.0
    return {
        "n_files": float(len(files)),
        "lines_k": lines / 1000.0,
        "auth": has(lambda f: bool(SENSITIVE.search(f))),
        "backend": has(lambda f: f.startswith("backend/") or f == "app.py"),
        "frontend": has(lambda f: f.startswith("frontend/")),
        "infra": has(lambda f: f.startswith(("infra/", ".github/")) or f in ("Dockerfile", "docker-compose.yml")),
        "tests": has(lambda f: f.startswith("tests/")),
        "docs_only": docs_only,
    }


class LogisticModel:
    """Batch gradient descent logistic regression with z score feature scaling."""

    def __init__(self, lr: float = 0.3, epochs: int = 1500, l2: float = 0.01) -> None:
        self.lr, self.epochs, self.l2 = lr, epochs, l2
        self.w = [0.0] * len(FEATURES)
        self.b = 0.0
        self.mu = [0.0] * len(FEATURES)
        self.sd = [1.0] * len(FEATURES)

    def _scale(self, x):
        return [(v - m) / s for v, m, s in zip(x, self.mu, self.sd)]

    @staticmethod
    def _sigmoid(z: float) -> float:
        return 1.0 / (1.0 + math.exp(-max(min(z, 30), -30)))

    def fit(self, X, y):
        n = len(X)
        cols = list(zip(*X))
        self.mu = [sum(c) / n for c in cols]
        self.sd = [max((sum((v - m) ** 2 for v in c) / n) ** 0.5, 1e-6) for c, m in zip(cols, self.mu)]
        Xs = [self._scale(x) for x in X]
        for _ in range(self.epochs):
            gw = [0.0] * len(self.w)
            gb = 0.0
            for xi, yi in zip(Xs, y):
                err = self._sigmoid(sum(w * v for w, v in zip(self.w, xi)) + self.b) - yi
                for j, v in enumerate(xi):
                    gw[j] += err * v
                gb += err
            self.w = [w - self.lr * (g / n + self.l2 * w) for w, g in zip(self.w, gw)]
            self.b -= self.lr * gb / n
        return self

    def predict_proba(self, x) -> float:
        return self._sigmoid(sum(w * v for w, v in zip(self.w, self._scale(x))) + self.b)

    def accuracy(self, X, y) -> float:
        hits = sum(1 for xi, yi in zip(X, y) if (self.predict_proba(xi) >= 0.5) == bool(yi))
        return hits / len(X)


def load_history():
    path = ROOT / "ci" / "data" / "change_history.csv"
    X, y = [], []
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            X.append([float(row[f]) for f in FEATURES])
            y.append(int(row["failed"]))
    return X, y


def impacted_tests(files):
    """Map changed backend modules to the test modules that import them."""
    tests_dir = ROOT / "tests"
    mapping = {}
    for t in tests_dir.glob("test_*.py"):
        text = t.read_text(encoding="utf-8")
        mods = set(re.findall(r"from backend\.(\w+) import", text))
        mapping[f"tests.{t.stem}"] = mods
    selected = set()
    for f in files:
        if f.startswith("tests/") and f.endswith(".py"):
            selected.add(f"tests.{Path(f).stem}")
        elif f.startswith("backend/"):
            mod = Path(f).stem
            for test_mod, imports in mapping.items():
                # orchestrator and api_server pull in nearly every module
                if mod in imports or "orchestrator" in imports or "api_server" in imports:
                    selected.add(test_mod)
        elif f.startswith("frontend/"):
            selected.add("tests.test_advisor")  # UI copy compliance checks live here
    return sorted(selected), sorted(mapping)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="")
    ap.add_argument("--files", nargs="*", help="Explicit file list, simulates a pull request")
    args = ap.parse_args()

    files = args.files if args.files else changed_files(args.base)
    feats = extract_features(files)
    X, y = load_history()
    model = LogisticModel().fit(X, y)
    risk = model.predict_proba([feats[f] for f in FEATURES])
    level = "high" if risk >= 0.6 else "medium" if risk >= 0.3 else "low"

    selected, all_tests = impacted_tests(files)
    docs_only = feats["docs_only"] == 1.0
    run_full = not docs_only and (level == "high" or feats["infra"] == 1.0 or not selected)
    test_modules = [] if docs_only else all_tests if run_full else selected

    weights = sorted(zip(FEATURES, model.w), key=lambda kv: -abs(kv[1]))
    report = {
        "changedFiles": len(files),
        "features": feats,
        "riskProbability": round(risk, 3),
        "riskLevel": level,
        "modelTrainingAccuracy": round(model.accuracy(X, y), 3),
        "trainingSamples": len(X),
        "topRiskDrivers": [{"feature": k, "weight": round(w, 3)} for k, w in weights[:4]],
        "runFullSuite": run_full,
        "selectedTests": test_modules,
        "skippedTests": sorted(set(all_tests) - set(test_modules)),
    }
    write_json("change_analysis.json", report)
    gh_output(risk_level=level, risk=round(risk, 3), run_full=str(run_full).lower(), tests=" ".join(test_modules))

    log(f"Changed files: {len(files)}")
    log(f"Predicted failure risk: {risk:.1%} ({level})  model accuracy {report['modelTrainingAccuracy']:.0%} on {len(X)} builds")
    log(f"Top drivers: {', '.join(d['feature'] for d in report['topRiskDrivers'])}")
    log(f"Tests to run: {' '.join(test_modules) or 'none (documentation only change)'}{'  (full suite)' if run_full else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
