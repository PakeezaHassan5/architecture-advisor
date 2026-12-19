# AI Architecture Advisor

Grounded, cited software architecture recommendations, delivered through an AI driven CI/CD pipeline.

## Website pages

| URL | Page |
| --- | --- |
| `/` | Landing page: hero, live demo (no login), features, process, styles, platform, use cases, FAQ |
| `/styles` | Public architecture styles library with search, sorting and detail view |
| `/platform` | Live telemetry and the latest AI CI/CD pipeline run |
| `/login`, `/signup` | Account access |
| `/app`, `/app/knowledge`, `/app/history`, `/app/pipeline`, `/app/account` | The studio (login required) |

## Features

* **Accounts**: sign up, log in, log out. PBKDF2 hashed passwords, HttpOnly SameSite session cookies, brute force lockout, private per account history and reports.
* **Advisor Studio**: guided requirement input, quality attribute sliders, team, budget and traffic guardrails, ranked recommendations across 10 curated styles with citations, curated stacks, tradeoff matrix, component topology, what if refinement, Markdown and PDF export, feedback.
* **Knowledge Base** and **History** views.
* **AI Pipeline** page: live service telemetry and the latest pipeline run.
* **Account** page: profile and usage statistics.

## Run locally

```powershell
python app.py
```

Open `http://127.0.0.1:8000/` and create an account.

## Tests and lint

```powershell
python -m unittest discover -s tests -v
```

```powershell
ruff check .
```

## AI CI/CD pipeline

```powershell
python ci/run_pipeline.py
```

Runs all 10 stages locally (change risk analysis, lint, tests, AI code review, build, staging deploy, smoke test, AI canary analysis, promote or rollback, AI infra optimizer) and publishes the result to the AI Pipeline page. Add `--simulate-regression 60` to watch an automatic rollback.

| Script | AI technique |
| --- | --- |
| `ci/ai_change_analyzer.py` | Logistic regression risk model + test impact analysis |
| `ci/ai_code_review.py` | LLM review (pinned model) with static analyzer fallback |
| `ci/canary_analyzer.py` | Mann Whitney U, z test and EWMA anomaly detection |
| `ci/ai_infra_optimizer.py` | Holt Winters forecasting and cost based right sizing |
| `ci/smoke_test.py` | End to end user journey check |

GitHub Actions: `.github/workflows/ci-cd.yml` (every push and PR) and `.github/workflows/infra-optimizer.yml` (nightly). Infrastructure: `Dockerfile`, `docker-compose.yml`, `infra/terraform/`, `infra/deploy.sh`.

## Report

Step by step report: `docs/AI_CICD_Automation_Report.md` and `docs/AI_CICD_Automation_Report.docx` (rebuild with `python docs/build_report_docx.py`).

## Deploying online

A step by step guide for hosting the frontend on Vercel and the backend on Render, starting from creating the GitHub repository, is in [docs/deployment/Deployment_Guide_Vercel_Render.pdf](docs/deployment/Deployment_Guide_Vercel_Render.pdf). The config files it uses are `frontend/vercel.json`, `render.yaml` and `requirements.txt`.
