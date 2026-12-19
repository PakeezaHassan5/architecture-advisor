# Employing AI Automation Techniques in CI/CD Pipelines for the AI Architecture Advisor

**COMSATS University Islamabad**
**Lahore Campus**
**Course:** Software Construction and Development
**Assignment:** Theory Assignment 4
**Project:** AI Architecture Advisor
**Group Members**
- Fatima Khalid (FA23-BSE-049)
- Pakeeza Hassan (FA23-BSE-151)
**Date:** 19 December 2026
**Repository paths referenced in this report are relative to the project root.**

---

## 1. Executive Summary

This report documents, step by step, how AI and machine learning techniques were built into the CI/CD pipeline of the AI Architecture Advisor so that deployments and infrastructure decisions are made from data instead of guesswork.

Five AI automations were implemented and run end to end on the real project:

| # | AI technique | Pipeline stage | What it decides | Measured result |
|---|---|---|---|---|
| 1 | Logistic regression (risk model) + import graph analysis | Change analysis | How risky a change is and which tests to run | 75% accuracy on 120 past builds; a docs only change scored 1.7% risk and skipped tests; an auth + infra change scored 77.6% and ran the full suite |
| 2 | LLM code review (pinned `gpt-4o-2024-08-06`) with static analyzer fallback | Pull request review | Whether a PR has blocking defects | Caught 4 of 4 seeded defects (hard coded secret, SQL injection, bare except, UI rule violation) |
| 3 | Statistical canary analysis (Mann Whitney U, two proportion z test, EWMA control limits) | Staging verification | PROMOTE or ROLLBACK | Detected a +316% latency regression (p < 0.0001) that the fixed 300 ms limit missed, and rolled back automatically |
| 4 | Holt Winters time series forecasting + cost optimisation | Nightly infra job | Instance type, count and autoscaling range | Forecast peak 122 rpm (RMSE 6.0); recommended 2 x t3.micro, saving 45.56 USD per month (75%) versus the current 2 x t3.medium |
| 5 | AWS predictive scaling + CloudWatch anomaly detection band | Production runtime | Scale out ahead of demand, alert on abnormal 5xx | Declared in Terraform (`infra/terraform/main.tf`) |

The complete local pipeline (10 stages) runs in **12 to 30 seconds** depending on the machine and passes; all **24 automated tests** pass; lint and security rules pass.

The product itself was also completed as a **full public website** in the original warm brown colour palette:

* a marketing **home page** with a live, no login demo of the recommendation engine, plus a public **Styles library** and a **Platform** page that shows the CI/CD pipeline results live;
* real URLs for every page (`/`, `/styles`, `/platform`, `/login`, `/signup`, `/app/...`) with working browser back and forward;
* **login and sign up** with secure sessions, private per account history, an **Account** page and an in app **AI Pipeline** page.

---

## 2. Starting Point

Before this work the project was the "40 percent" milestone build:

* Python standard library HTTP server (`backend/api_server.py`) and a vanilla JavaScript single page app (`frontend/`).
* SQLite persistence, a curated knowledge base of 10 architecture styles, and 15 unit tests.
* **No accounts**: history was tied to a random browser ID in `localStorage`, so anyone who guessed a report ID could open it.
* **No CI/CD**: no build, no deployment definition, no infrastructure as code, no monitoring endpoint.

---

## 3. Step by Step Implementation

### Step 1: Complete the product (website, authentication and UI/UX)

Deployment automation is only meaningful for a releasable product, so the website was finished first.

**1.1 Backend authentication (`backend/auth.py`)**

* New tables `users` and `auth_sessions`.
* Passwords hashed with **PBKDF2 HMAC SHA256**, 200,000 iterations, unique 16 byte salt per user; comparison with `hmac.compare_digest` (constant time).
* Unknown emails still run a hash so attackers cannot detect which emails exist (timing equalisation).
* Sessions: 32 byte random token, only its SHA256 hash stored in the database, 7 day expiry.
* **Brute force protection**: 5 failed attempts per IP and email inside 5 minutes returns HTTP 429.
* Validation: name 2 to 80 characters, valid email, password at least 8 characters with a letter and a number.

**1.2 API hardening (`backend/api_server.py`)**

* Session cookie is `HttpOnly; SameSite=Strict` (plus `Secure` in production), so JavaScript can never read it.
* New endpoints: `POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.
* Every recommendation, history, follow up, feedback and export call now requires login and checks **ownership**: another user gets 404 for your report.
* State changing requests must be `application/json` (CSRF defence, returns 415 otherwise).
* Security headers on every response: Content Security Policy, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`.
* New ops endpoints used by the AI stages: `/api/metrics` (JSON), `/metrics` (Prometheus format), `/api/pipeline/latest`, and `/api/health` now reports version, git SHA, environment and uptime (`backend/metrics.py`).

**1.3 Frontend (same palette: espresso `#332014`, primary brown `#865634`, copper `#b27848`, oat `#f4ece1`, page `#faf5ee`)**

* Split screen **auth page**: dark espresso brand panel with value proposition; card with animated Log in / Sign up switch, show/hide password, live password strength meter, confirm password, advisory consent checkbox, inline errors.
* **User menu** with avatar initials, name, email, "My account", "My evaluations", "Log out".
* **Loading state** that walks through the four engine steps, **toast notifications**, skeleton loaders, a proper empty state in History, smooth scroll to results on small screens.
* New **AI Pipeline** page (live KPIs, stage timeline, AI insights) and **Account** page (profile, usage stats).
* Accessibility and responsiveness: visible focus rings, ARIA roles on tabs and menus, `prefers-reduced-motion` support, no horizontal overflow at 375 px (verified).
* The project rule "no hyphens in visible UI text" is preserved and still enforced by the test suite.

**1.4 Public website and page routing**

The app used to open straight onto a login screen. It is now a complete website with three areas, all served by the same single page application:

| Area | URLs | Access |
|---|---|---|
| Public website | `/`, `/styles`, `/platform` | Anyone |
| Account pages | `/login`, `/signup` | Logged out visitors (logged in users are sent to the studio) |
| Studio | `/app`, `/app/knowledge`, `/app/history`, `/app/pipeline`, `/app/account` | Login required |

* **Client side router** (`frontend/app.js`): uses the browser History API so each page and studio tab has its own address, its own browser tab title, and works with back, forward, refresh and bookmarks. Internal links are intercepted so the page never fully reloads. The server already returns `index.html` for any unknown non API path, so deep links such as `/app/history` load directly.
* **Auth aware redirects:** opening a studio URL while logged out goes to `/login` and, after logging in, back to the page that was requested. Logging out returns to the home page. When a user is logged in, the website navigation shows "Open studio" instead of "Log in" and "Get started".
* **Home page sections:** sticky navigation with a mobile hamburger menu; hero with an animated product preview card; "grounded in the published work of" author strip; key numbers band; **live demo**; six feature cards; four step "How it works"; preview of all ten styles; AI pipeline teaser; use cases for students, startups and enterprise teams; FAQ accordion; final call to action; four column footer.
* **Live demo without an account:** a new public endpoint `POST /api/preview` runs the real grounding engine on one of the five preset scenarios and returns the top three styles with scores and fit drivers. It only accepts preset IDs and stores nothing, so it cannot be used to write data or spend LLM budget.
* **Styles library page:** search, sort chips (A to Z, most scalable, simplest, most secure), capability bars on each card, and a detail dialog with all eight ratings, strengths, weaknesses, curated stacks and citation.
* **Platform page:** live version, uptime, p95 latency and error rate from `/api/metrics`, plus the latest pipeline run, AI insights and the list of security protections.
* **Polish:** sections fade in on scroll, the navigation gains a shadow when scrolling, and all motion is disabled for users who prefer reduced motion. No horizontal overflow at 375 px was verified on the home page.

| Home page hero | Live demo (no account needed) |
|---|---|
| ![Home](screenshots/10_home_hero.jpg) | ![Demo](screenshots/11_home_demo.jpg) |

| Features section | Call to action and footer |
|---|---|
| ![Features](screenshots/12_home_features.jpg) | ![Footer](screenshots/13_home_cta_footer.jpg) |

| Styles library | Style detail dialog |
|---|---|
| ![Styles](screenshots/14_styles_library.jpg) | ![Detail](screenshots/15_style_detail.jpg) |

| Platform page (live pipeline data) | Login page |
|---|---|
| ![Platform](screenshots/16_platform_page.jpg) | ![Login](screenshots/01_login.jpg) |

| Sign up | Advisor Studio (logged in) |
|---|---|
| ![Sign up](screenshots/02_signup.jpg) | ![Studio](screenshots/03_studio.jpg) |

| Recommendation results |
|---|
| ![Results](screenshots/04_results.jpg) |

**1.5 Tests (`tests/test_auth_api.py`)**: nine HTTP integration tests start a real server on a random port and verify security headers, login required, signup validation, the full sign up / logout / login cycle, brute force lockout, **report privacy between users**, CSRF content type enforcement, the public live demo endpoint, and that every website and studio URL serves the page. Total: **24 tests, all passing**.

Repeated pipeline runs exposed one intermittent failure: when the server rejected a POST early (HTTP 415) without reading the request body, Windows reset the connection. The server now always drains the body before replying, and the suite passed 6 consecutive runs afterwards.

---

### Step 2: Containerise and define infrastructure as code

| File | Purpose |
|---|---|
| `Dockerfile` | Multi stage build. Stage 1 runs the entire test suite, so a broken build can never produce an image. Stage 2 is a slim runtime as a non root user (UID 10001) with a `HEALTHCHECK` on `/api/health`, data on a volume, secure cookies on. |
| `docker-compose.yml` | Single host deployment for local or VM use. |
| `infra/terraform/main.tf` | AWS: Application Load Balancer, target group health checked on `/api/health`, launch template (IMDSv2 enforced), Auto Scaling Group with rolling instance refresh at 100% minimum healthy, **target tracking (CPU 60%)** and **predictive scaling** policies, and a **CloudWatch anomaly detection alarm** on 5xx errors. |
| `infra/terraform/terraform.tfvars` | Current sizing (2 x t3.medium, ASG 2 to 4). This is the file the AI optimizer proposes changes to. |
| `infra/deploy.sh` | Blue/green deploy for a single Docker host: start new slot, run smoke test + canary analysis, switch nginx only if both pass, otherwise remove the new slot (automatic rollback). |

---

### Step 3: AI change risk scoring and test impact analysis

**Script:** `ci/ai_change_analyzer.py` (first job in the pipeline)

**How it works**

1. Collect the files changed against the base branch (`git diff --name-only base...HEAD`).
2. Extract 8 features: number of files, thousands of lines, and flags for sensitive modules (auth, security, data tier, API server, config), backend, frontend, infrastructure/CI, tests and documentation only.
3. Train a **logistic regression** model (z score scaling, L2 regularised gradient descent, implemented in pure Python) on the build history in `ci/data/change_history.csv` (120 builds, 39 failures).
4. Predict the probability that this change breaks the build: low < 30%, medium 30 to 60%, high ≥ 60%.
5. Parse `from backend.x import` statements in every test module to build an **import graph**, then select only the tests that exercise the changed modules.
6. Policy: documentation only → skip tests; high risk or any infrastructure change → full suite; otherwise only impacted tests. Results are exported as GitHub Actions outputs (`risk_level`, `run_full`, `tests`) that the next job consumes.

**Results on real scenarios**

| Simulated change | Predicted risk | Tests selected |
|---|---|---|
| `README.md` only | 1.7% (low) | none, documentation only |
| `frontend/app.js` | 31.0% (medium) | `tests.test_advisor` only (UI compliance) |
| `frontend/styles.css` + `README.md` | 47.1% (medium) | `tests.test_advisor` only |
| `backend/auth.py` + `backend/api_server.py` + `infra/terraform/main.tf` | 77.6% (high) | full suite |
| Whole project (first commit) | 100% (high) | full suite |

Model training accuracy is 75%. Strongest learned drivers: documentation only (lowers risk), lines changed, files changed, backend touched.

**Note on data:** this project had no CI history yet, so `change_history.csv` was seeded with 120 representative builds. In production the pipeline appends each real build outcome to this file, so the model retrains on the team's own history every run.

---

### Step 4: AI code review on every pull request

**Script:** `ci/ai_code_review.py` (job `ai-review`, pull requests only)

1. The PR diff is sent to the **same pinned LLM the product already uses** (`gpt-4o-2024-08-06`, key from the `OPENAI_API_KEY` repository secret) at temperature 0 with a JSON response format, asking for correctness bugs, security issues (auth, injection, secrets, XSS) and violations of the project's UI text rule.
2. If no key is configured or the API fails, a **deterministic static analyzer** runs the same categories so the pipeline never blocks on an external service.
3. Findings are written to `reports/ai_review.json` and a Markdown table that the workflow posts (or updates) as a PR comment with the change risk level.
4. Any **critical** finding fails the job and blocks the merge.

**Verification:** the static engine was given a diff containing four seeded defects and reported all four: hard coded secret (critical), SQL built with string formatting (critical), bare `except` (major), hyphen in visible UI text (major). On the real codebase it reports 0 findings.

---

### Step 5: Quality gate, build and image scan

* `ruff check .` with pycodestyle, pyflakes, bugbear and **bandit security** rules (`ruff.toml`). Result: all checks passed.
* Tests chosen by Step 3, run under `coverage`, with a minimum of 70% line coverage on `backend/`.
* Docker Buildx build with layer caching, tagged with the commit SHA, then **Trivy** vulnerability scan: any fixable HIGH or CRITICAL CVE fails the build. The image is pushed to GitHub Container Registry only on `main`.

---

### Step 6: Staging deploy, smoke test and AI canary analysis

**Smoke test (`ci/smoke_test.py`)**: the real user journey against the deployed URL, 8 checks: health, unauthenticated access blocked, sign up creates session, session resolves user, recommendation generated (expects Modular Monolith for the reference scenario), history persisted, PDF export valid, logout ends session. **Result: 8 of 8 passed.**

**AI canary analysis (`ci/canary_analyzer.py`)**

1. Warm up, then send 120 probes across 5 endpoints and record latency and errors.
2. Compare with the **baseline** from the last good release using:
   * **Mann Whitney U test** (non parametric, so no normality assumption) for latency regression; fail only if p < 0.01 **and** the median is more than 25% slower (statistically and practically significant);
   * **two proportion z test** on error rates;
   * **EWMA control limits** (α = 0.3, 3σ) to catch latency spikes inside the window;
   * hard SLO gates: p95 ≤ 300 ms and error rate ≤ 1%.
3. Verdict **PROMOTE** (and the run becomes the new baseline) or **ROLLBACK** (exit code 1, the deployment is discarded).

**Results**

| Run | p50 | p95 | Mann Whitney result | Verdict |
|---|---|---|---|---|
| First release | 18.96 ms | 29.55 ms | no baseline, recorded | PROMOTE |
| Normal release | 19.12 ms | 29.99 ms | median +1%, p = 0.378 | PROMOTE |
| Simulated slow release (+60 ms injected) | 78.92 ms | 92.29 ms | median +316%, p < 0.0001 | **ROLLBACK** |

The key finding: the slow release **still passed the fixed 300 ms SLO**, so a traditional threshold check would have shipped it. The statistical comparison against the baseline caught it and rolled it back automatically.

---

### Step 7: Production rollout with automatic rollback

Job `production` in `.github/workflows/ci-cd.yml`:

1. Protected GitHub **environment** (manual approval gate) and short lived AWS credentials through OIDC role assumption (no stored AWS keys).
2. `terraform apply` with the new image triggers a **rolling instance refresh** at 100% minimum healthy capacity, so there is no downtime.
3. Post deploy verification: smoke test + canary analysis against the production URL.
4. On failure: the previous image (stored as the `last_good_image` ASG tag) is re applied by Terraform: **automatic rollback**.
5. On success: the new image is recorded as the last good image.

---

### Step 8: AI infrastructure optimisation (nightly)

**Script:** `ci/ai_infra_optimizer.py`, workflow `.github/workflows/infra-optimizer.yml` (cron 02:00 UTC)

1. Load daily peak requests per minute (`ci/data/traffic_history.csv`, 45 days) and, if available, live `/api/metrics`.
2. Fit an **additive Holt Winters** model (level, trend, weekly seasonality) with a grid search over 60 combinations of α, β, γ, choosing the lowest RMSE. Best: α 0.1, β 0.1, γ 0.5, **RMSE 6.0 rpm**.
3. Forecast 14 days; take the upper 95% band (forecast + 1.96 × RMSE): **122 rpm peak, 133 rpm upper bound**.
4. Convert to compute: requests × 1.3 headroom × measured service time (18.2 ms from the canary run, weighted ×4 for heavy endpoints) ÷ 60% target utilisation → **0.35 vCPU** needed.
5. Evaluate an instance catalog (t3 burstable at 40% baseline, c6i compute optimised) with a high availability floor of 2 instances and pick the cheapest option.
6. Compare with `terraform.tfvars`; if they differ (**drift**), the workflow edits the tfvars and opens a **pull request** for a human to approve. It never applies infrastructure changes on its own.

**Result**

| | Current | AI recommendation |
|---|---|---|
| Instances | 2 x t3.medium | 2 x t3.micro |
| Autoscaling | 2 to 4 | 2 to 3 |
| Monthly cost | 60.74 USD | 15.18 USD |
| **Saving** | | **45.56 USD per month (75%)** |

Runtime safety nets stay in place: AWS **predictive scaling** (machine learning forecast of CPU) and target tracking scale the fleet out if the forecast is wrong, and the **anomaly detection band** alarm fires when 5xx errors leave their learned normal range.

---

### Step 9: Local pipeline runner and the AI Pipeline page

`ci/run_pipeline.py` runs the same 10 stages on a developer machine (no cloud account needed), starting a real staging instance on port 8100 with an isolated database. It writes `reports/pipeline_run.json` plus per stage logs in `reports/logs/`, and both the public **Platform** page (`/platform`) and the studio's **AI Pipeline** tab read that file through `/api/pipeline/latest`, so visitors can see the latest pipeline result on the live website.

```
python ci/run_pipeline.py                           # normal run
python ci/run_pipeline.py --simulate-regression 60  # demonstrates automatic rollback
```

**Recorded run (all passed, 30.3 s total; recorded before the two website tests were added, so it shows 22 tests)**

| # | Stage | AI | Time | Result |
|---|---|---|---|---|
| 1 | Change risk analysis | yes | 2.8 s | full suite selected |
| 2 | Lint and static security | | 0.1 s | passed |
| 3 | Unit and integration tests | | 17.1 s | 22 passed |
| 4 | AI code review | yes | 1.4 s | 0 findings |
| 5 | Build release artifact | | 0.1 s | bundle built (Docker image in CI) |
| 6 | Deploy to staging | | 1.5 s | started |
| 7 | Smoke test | | 2.6 s | 8 of 8 |
| 8 | AI canary analysis | yes | 3.6 s | PROMOTE |
| 9 | Promote to production | | 0.1 s | promoted, baseline updated |
| 10 | AI infra optimizer | yes | 1.0 s | 2 x t3.micro recommended |

| AI Pipeline page: live KPIs | AI Pipeline page: stage timeline |
|---|---|
| ![KPIs](screenshots/05_pipeline_kpis.jpg) | ![Stages](screenshots/06_pipeline_stages.jpg) |

| Account page | Mobile login | Mobile studio |
|---|---|---|
| ![Account](screenshots/07_account.jpg) | ![Mobile login](screenshots/08_mobile_login.jpg) | ![Mobile app](screenshots/09_mobile_app.jpg) |

---

## 4. Pipeline Architecture

```
 push / pull request
        │
        ▼
 [1 AI change analysis] ──risk, test list──┐
        │                                  │
        ├──────────────► [3 AI code review → PR comment]   (pull requests)
        ▼                                  │
 [2 Lint + AI selected tests + coverage] ◄─┘
        ▼
 [4 Docker build → Trivy scan → push to GHCR]
        ▼                                         (main branch only)
 [5 Staging: smoke test → AI canary analysis] ── ROLLBACK ──► stop
        ▼ PROMOTE
 [6 Approval gate → Terraform rolling refresh → verify] ── fail ──► auto rollback
        ▼
 production  ◄── AWS predictive scaling + anomaly alarm
        ▲
 [Nightly: AI infra optimizer → right sizing pull request]
```

---

## 5. How to Run Everything

```powershell
python app.py                                   # website at http://127.0.0.1:8000 (home, /styles, /platform, /login, /app)
python -m unittest discover -s tests -v         # 24 tests
python ci/run_pipeline.py                       # full local AI pipeline
python ci/ai_change_analyzer.py --files backend/auth.py
python ci/ai_code_review.py
python ci/canary_analyzer.py --url http://127.0.0.1:8000
python ci/ai_infra_optimizer.py
```

For GitHub: push the repository, add the `OPENAI_API_KEY`, `AWS_DEPLOY_ROLE_ARN` and `TF_STATE_BUCKET` secrets, create `staging` and `production` environments (with required reviewers on production) and set the `PRODUCTION_URL` variable.

---

## 6. Results and Benefits

| Area | Before | After |
|---|---|---|
| Test selection | Full manual selection | Documentation changes skip tests; eligible UI changes can run only impacted tests |
| Code review | Manual only | Automatic LLM/static review on every PR, blocking on critical issues |
| Bad release detection | None | Statistical canary caught a +316% regression a fixed threshold missed |
| Recovery | Manual | Automatic rollback on staging; production rollback is configured for the optional AWS workflow |
| Infrastructure cost | Fixed sizing | Forecast based right sizing: 75% (45.56 USD per month) saving proposed |
| Website | Single screen app opening on a form | Public home page with live demo, styles library, platform page, real URLs and auth aware routing |
| Security | Open reports, no accounts | Hashed passwords, HttpOnly sessions, ownership checks, lockout, CSP, image CVE scan |

---

## 7. Challenges, Limitations and Future Work

* The risk model and traffic forecast start from seeded history; accuracy improves as real builds and traffic are appended.
* The LLM review needs an API key; without one the static analyzer is used (lower recall for logic bugs).
* Docker and Terraform could not be executed on the development machine (not installed); the Terraform files and workflows were written and the workflow YAML validated, but have not yet run against a real AWS account. The local runner substitutes a release bundle for the image and a local process for the staging host.
* The login rate limiter is in memory, so with several instances it is per instance; a shared store (Redis) would make it global.
* Next steps: feed real production latency into the canary baseline, add flaky test detection, and add cost anomaly alerts from AWS Cost Explorer.

---

## 8. Conclusion

The AI Architecture Advisor combines a grounded architecture recommendation service with an automated delivery pipeline. Automated tests, linting, container scanning, smoke tests and statistical canary checks provide repeatable quality gates, while AI-assisted change analysis, code review and infrastructure forecasting help prioritize review and operational decisions. The local test suite passed all 24 tests during preparation of this report. Cloud infrastructure changes remain subject to human approval, and the AWS production workflow has not been exercised against a live AWS account. These limits are documented so that measured local results are not confused with production validation.

## 9. Files Added or Changed

**Product:** `backend/auth.py` (new), `backend/metrics.py` (new), `backend/api_server.py`, `backend/config.py`, `frontend/index.html`, `frontend/app.js`, `frontend/styles.css`, `tests/test_auth_api.py` (new), `tests/test_advisor.py` (selector allowlist). The website work added the public pages, router and live demo to `frontend/index.html`, `frontend/app.js` and `frontend/styles.css`, and the `POST /api/preview` endpoint to `backend/api_server.py`.

**CI/CD and infrastructure:** `.github/workflows/ci-cd.yml`, `.github/workflows/infra-optimizer.yml`, `ci/_common.py`, `ci/ai_change_analyzer.py`, `ci/ai_code_review.py`, `ci/canary_analyzer.py`, `ci/ai_infra_optimizer.py`, `ci/smoke_test.py`, `ci/run_pipeline.py`, `ci/data/change_history.csv`, `ci/data/traffic_history.csv`, `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `infra/terraform/*`, `infra/deploy.sh`, `ruff.toml`, `requirements-dev.txt`.
