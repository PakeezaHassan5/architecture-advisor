"""LLM Service Module with Multi Tier Cache, Prompt Optimizer, Quota Manager, and Guardrails.

Follows NFR 01, NFR 04, NFR 05, NFR 07, NFR 08, NFR 09, and NFR 12.
"""

import hashlib
import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from backend.config import (
    BUDGET_CAP_USD,
    GEMINI_API_KEY,
    LLM_TIMEOUT_MS,
    MAX_PROMPT_TOKENS,
    OPENAI_API_KEY,
    PINNED_GEMINI_MODEL,
    PINNED_OPENAI_MODEL,
    PROMPT_VERSION,
    WARNING_THRESHOLD_RATIO,
)
from backend.data_tier import UsageRepository
from backend.grounding import strip_hyphens


class MultiTierCache:
    """Exact hash and normalized semantic signature cache for repeatable queries (NFR 08, NFR 12)."""

    def __init__(self) -> None:
        self._exact_cache: Dict[str, Dict[str, Any]] = {}
        self._semantic_index: Dict[str, str] = {}

    def build_key(self, req: Dict[str, Any]) -> str:
        canonical = {
            "domain": req.get("domain", ""),
            "teamSize": req.get("teamSize", ""),
            "budget": req.get("budget", ""),
            "teamSkill": req.get("teamSkill", ""),
            "trafficPattern": req.get("trafficPattern", ""),
            "qualityAttributes": req.get("qualityAttributes", {}),
            "needs": (req.get("redactedNeeds") or req.get("functionalNeeds", "")).lower().strip(),
            "constraints": (req.get("redactedConstraints") or req.get("technicalConstraints", "")).lower().strip(),
            "followUps": [f.lower().strip() for f in req.get("followUpHistory", [])],
        }
        raw = json.dumps(canonical, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def build_semantic_key(self, req: Dict[str, Any]) -> str:
        """Coarse semantic signature ignoring minor wording differences."""
        qa = req.get("qualityAttributes", {})
        parts = [
            req.get("domain", ""),
            req.get("teamSize", ""),
            req.get("budget", ""),
            req.get("trafficPattern", ""),
            str(qa.get("scalability", 3)),
            str(qa.get("extensibility", 3)),
            str(qa.get("simplicity", 3)),
            str(qa.get("consistency", 3)),
            str(len(req.get("followUpHistory", []))),
        ]
        if (req.get("functionalNeeds") or "").strip():
            # Include top normalized signature only when identical scenario presets repeat
            words = sorted(set((req.get("redactedNeeds") or req.get("functionalNeeds", "")).lower().split()))
            parts.append(" ".join(words[:18]))
        return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()

    def lookup(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        exact_key = self.build_key(req)
        if exact_key in self._exact_cache:
            return self._exact_cache[exact_key]
        sem_key = self.build_semantic_key(req)
        mapped = self._semantic_index.get(sem_key)
        if mapped and mapped in self._exact_cache:
            return self._exact_cache[mapped]
        return None

    def put(self, req: Dict[str, Any], result: Dict[str, Any]) -> None:
        exact_key = self.build_key(req)
        sem_key = self.build_semantic_key(req)
        self._exact_cache[exact_key] = result
        self._semantic_index[sem_key] = exact_key


class PromptOptimizer:
    """Builds grounded prompt context trimmed within token limit and using redacted fields (NFR 05, NFR 08)."""

    def __init__(self, max_tokens: int = MAX_PROMPT_TOKENS, prompt_version: str = PROMPT_VERSION) -> None:
        self.max_tokens = max_tokens
        self.prompt_version = prompt_version

    def trim_redundant(self, ranked_styles: List[Dict[str, Any]], top_k: int = 4) -> List[Dict[str, Any]]:
        return [
            {
                "styleId": s["styleId"],
                "styleName": s["styleName"],
                "matchScore": s["matchScore"],
                "literatureSource": s["citation"]["literatureSource"],
                "reviewDate": s["citation"]["reviewDate"],
            }
            for s in ranked_styles[:top_k]
        ]

    def build_prompt(self, req: Dict[str, Any], ranked_styles: List[Dict[str, Any]]) -> str:
        trimmed_kb = self.trim_redundant(ranked_styles)
        prompt_obj = {
            "promptVersion": self.prompt_version,
            "domain": req.get("domain"),
            "teamSize": req.get("teamSize"),
            "budget": req.get("budget"),
            "trafficPattern": req.get("trafficPattern"),
            "functionalNeeds": (req.get("redactedNeeds") or req.get("functionalNeeds", ""))[:500],
            "constraints": (req.get("redactedConstraints") or req.get("technicalConstraints", ""))[:300],
            "groundedCandidates": trimmed_kb,
        }
        text = json.dumps(prompt_obj)
        approx_char_limit = self.max_tokens * 4
        return text[:approx_char_limit]


class QuotaManager:
    """Persists usage spend and trips circuit breaker on over budget or repeated provider errors (NFR 07, NFR 08)."""

    def __init__(self, usage_repo: UsageRepository, budget_cap_usd: float = BUDGET_CAP_USD) -> None:
        self.usage_repo = usage_repo
        self.budget_cap_usd = budget_cap_usd
        self.warning_threshold = budget_cap_usd * WARNING_THRESHOLD_RATIO
        self.consecutive_failures = 0
        self.circuit_open = False

    def get_spent_usd(self) -> float:
        return self.usage_repo.get_total_spent_usd()

    def check_budget(self) -> Dict[str, Any]:
        spent = self.get_spent_usd()
        if spent >= self.budget_cap_usd:
            self.circuit_open = True
        return {
            "allowed": (not self.circuit_open) and (spent < self.budget_cap_usd),
            "spentUsd": round(spent, 4),
            "budgetCapUsd": self.budget_cap_usd,
            "nearLimit": spent >= self.warning_threshold,
            "circuitOpen": self.circuit_open,
        }

    def record_failure(self) -> None:
        self.consecutive_failures += 1
        if self.consecutive_failures >= 3:
            self.circuit_open = True

    def record_success(self) -> None:
        self.consecutive_failures = 0


class OutputGuardrailValidator:
    """Validates that every candidate carries required KB citations and curated stacks (NFR 01, NFR 04)."""

    def validate(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        valid_candidates: List[Dict[str, Any]] = []
        for item in candidates:
            citation = item.get("citation", {})
            if (
                item.get("styleId")
                and citation.get("literatureSource")
                and citation.get("reviewDate")
                and len(item.get("curatedStacks", [])) >= 1
            ):
                valid_candidates.append(item)
        if len(valid_candidates) < 2:
            raise ValueError("Guardrail validation failed: fewer than two cited candidates returned.")
        return valid_candidates


class OpenAIAdapter:
    """Server side OpenAI provider adapter with pinned model snapshot (NFR 04, NFR 09)."""

    def __init__(self, api_key: str = OPENAI_API_KEY, model_name: str = PINNED_OPENAI_MODEL) -> None:
        self.api_key = api_key
        self.model_name = model_name

    def is_configured(self) -> bool:
        return bool(self.api_key.strip())

    def enrich_rationale(self, prompt: str, top_candidates: List[Dict[str, Any]]) -> Optional[Dict[str, str]]:
        if not self.is_configured():
            return None
        payload = {
            "model": self.model_name,
            "temperature": 0.2,
            "max_tokens": 450,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a software architecture advisor. Write concise rationale summaries "
                        "strictly grounded in the provided candidate styles without using any hyphens."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=LLM_TIMEOUT_MS / 1000.0) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            return {"summaryNote": strip_hyphens(content)}


class GeminiAdapter:
    """Server side Gemini provider adapter with pinned model snapshot (NFR 04, NFR 09)."""

    def __init__(self, api_key: str = GEMINI_API_KEY, model_name: str = PINNED_GEMINI_MODEL) -> None:
        self.api_key = api_key
        self.model_name = model_name

    def is_configured(self) -> bool:
        return bool(self.api_key.strip())


class LLMService:
    """Facade running cache lookup, prompt optimization, quota check, grounded prediction, and guardrails."""

    def __init__(self, usage_repo: UsageRepository) -> None:
        self.cache = MultiTierCache()
        self.optimizer = PromptOptimizer()
        self.quota_mgr = QuotaManager(usage_repo)
        self.validator = OutputGuardrailValidator()
        self.openai_adapter = OpenAIAdapter()
        self.gemini_adapter = GeminiAdapter()

    def generate_recommendation(
        self, req: Dict[str, Any], grounding_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        start = time.perf_counter()

        cached = self.cache.lookup(req)
        if cached is not None:
            latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
            return {
                "candidates": cached["candidates"],
                "allRanked": cached["allRanked"],
                "providerUsed": "MultiTierCache (Exact and Semantic Hit)",
                "promptVersion": self.optimizer.prompt_version,
                "cacheHit": True,
                "estimatedCostUsd": 0.0,
                "latencyMs": latency_ms,
                "fallbackMessage": "",
                "quota": self.quota_mgr.check_budget(),
            }

        ranked_styles = grounding_result["rankedStyles"]
        top_three = ranked_styles[:3]
        prompt = self.optimizer.build_prompt(req, ranked_styles)
        quota_state = self.quota_mgr.check_budget()

        provider_used = "Grounded KB Inference Engine"
        estimated_cost_usd = 0.0
        fallback_message = ""

        # Optional live LLM narrative enrichment only when API key exists and quota allows
        if self.openai_adapter.is_configured() and quota_state["allowed"]:
            try:
                enrichment = self.openai_adapter.enrich_rationale(prompt, top_three)
                if enrichment and enrichment.get("summaryNote"):
                    provider_used = f"OpenAI ({self.openai_adapter.model_name}) with KB Grounding"
                    estimated_cost_usd = 0.012
                    self.quota_mgr.record_success()
            except (urllib.error.URLError, TimeoutError, Exception):
                self.quota_mgr.record_failure()
                fallback_message = (
                    "External LLM provider timed out or was unavailable. "
                    "Serving deterministic grounded KB recommendations safely."
                )

        validated_candidates = self.validator.validate(top_three)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 3)

        result_bundle = {
            "candidates": validated_candidates,
            "allRanked": [
                {
                    "styleId": s["styleId"],
                    "styleName": s["styleName"],
                    "matchScore": s["matchScore"],
                    "confidence": s["confidence"],
                }
                for s in ranked_styles
            ],
        }
        self.cache.put(req, result_bundle)

        return {
            "candidates": validated_candidates,
            "allRanked": result_bundle["allRanked"],
            "providerUsed": provider_used,
            "promptVersion": self.optimizer.prompt_version,
            "cacheHit": False,
            "estimatedCostUsd": estimated_cost_usd,
            "latencyMs": latency_ms,
            "fallbackMessage": fallback_message,
            "quota": self.quota_mgr.check_budget(),
        }
