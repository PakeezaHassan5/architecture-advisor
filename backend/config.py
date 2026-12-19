"""Application configuration matching NFR 04, NFR 08, and NFR 09."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("ADVISOR_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = DATA_DIR / "advisor.db"
FRONTEND_DIR = BASE_DIR / "frontend"

# Cloud hosts such as Render set PORT and need the server to listen on all interfaces.
_CLOUD_PORT = os.environ.get("PORT", "")
HOST = os.environ.get("ADVISOR_HOST") or ("0.0.0.0" if _CLOUD_PORT else "127.0.0.1")  # noqa: S104
PORT = int(os.environ.get("ADVISOR_PORT") or _CLOUD_PORT or "8000")

# Pinned model snapshots and prompt version per NFR 09
PINNED_OPENAI_MODEL = "gpt-4o-2024-08-06"
PINNED_GEMINI_MODEL = "gemini-1.5-pro-002"
PROMPT_VERSION = "v1.4.0"

# Budget and quota defaults per NFR 08
BUDGET_CAP_USD = float(os.environ.get("ADVISOR_BUDGET_CAP_USD", "100.0"))
WARNING_THRESHOLD_RATIO = 0.80
MAX_PROMPT_TOKENS = 1500
LLM_TIMEOUT_MS = 8000

# Optional third party API keys loaded strictly from environment (NFR 04)
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

ADVISORY_NOTICE = (
    "Advisory Notice: Recommendations are decision support only and rely on our curated "
    "architecture knowledge base. Human architects make the final decision. Do not enter "
    "confidential business secrets, credentials, or personal customer data."
)
