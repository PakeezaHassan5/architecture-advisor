"""Knowledge Base Caching, Attribute Grounding, and Accurate Architecture Prediction Engine.

Implements InMemoryKBCache (sub millisecond lookup per NFR 12),
AttributeGroundingMatcher (weighted quality attributes, constraint guardrails,
and negation aware NLP matching), and KBRetrievalService (NFR 01).
All generated explanation text strictly avoids hyphens.
"""

import re
import time
from typing import Any, Dict, List, Tuple

from backend.data_tier import KnowledgeBaseRepository


NEGATION_CUES = {
    "no", "not", "avoid", "without", "never", "cannot", "cant", "dont",
    "exclude", "skip", "reject", "forbid", "eliminate", "minimize"
}


def strip_hyphens(text: str) -> str:
    """Guarantee zero hyphens in user facing text."""
    return text.replace("-", " ")


class InMemoryKBCache:
    """Holds curated architecture styles in memory for sub millisecond lookup (NFR 12)."""

    def __init__(self) -> None:
        self._patterns: List[Dict[str, Any]] = []
        self._last_updated: float = 0.0

    def get_patterns(self) -> List[Dict[str, Any]]:
        return list(self._patterns)

    def update_cache(self, patterns: List[Dict[str, Any]]) -> None:
        self._patterns = list(patterns)
        self._last_updated = time.time()

    def is_populated(self) -> bool:
        return len(self._patterns) > 0


class AttributeGroundingMatcher:
    """Scores and ranks architectural styles from KB against user requirements and constraints."""

    ATTRIBUTE_LABELS = {
        "scalability": "Scalability",
        "security": "Security",
        "performance": "Performance and Latency",
        "maintainability": "Maintainability",
        "extensibility": "Extensibility",
        "simplicity": "Simplicity and Speed",
        "consistency": "Data Consistency",
        "faultIsolation": "Fault Isolation",
    }

    def _normalize_tokens(self, text: str) -> Tuple[str, List[str]]:
        normalized = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())
        normalized = re.sub(r"\s+", " ", normalized).strip()
        tokens = normalized.split() if normalized else []
        return normalized, tokens

    def _phrase_negated(self, tokens: List[str], phrase_tokens: List[str]) -> Tuple[bool, bool]:
        """Return (found_positive, found_negated) using a 4 word lookback negation window."""
        n = len(phrase_tokens)
        if n == 0 or len(tokens) < n:
            return False, False
        pos_hit = False
        neg_hit = False
        for i in range(len(tokens) - n + 1):
            if tokens[i : i + n] == phrase_tokens:
                window_start = max(0, i - 4)
                preceding = set(tokens[window_start:i])
                if preceding & NEGATION_CUES:
                    neg_hit = True
                else:
                    pos_hit = True
        return pos_hit, neg_hit

    def _score_quality_attributes(
        self, style: Dict[str, Any], qa: Dict[str, int]
    ) -> Tuple[float, List[str], List[str]]:
        """Score quality attribute alignment out of 40 points."""
        caps = style["capabilities"]
        total_weight = 0.0
        weighted_fit = 0.0
        strengths_matched: List[str] = []
        gaps_noted: List[str] = []

        for key, label in self.ATTRIBUTE_LABELS.items():
            user_val = max(1, min(5, int(qa.get(key, 3))))
            style_val = caps.get(key, 3)
            weight = user_val / 5.0
            total_weight += weight

            if style_val >= user_val:
                fit = 1.0
                if user_val >= 4 and style_val >= 4:
                    strengths_matched.append(f"Strong {label} ({style_val} out of 5)")
            else:
                deficit = user_val - style_val
                fit = max(0.0, 1.0 - 0.30 * deficit)
                if user_val >= 4 and deficit >= 2:
                    gaps_noted.append(f"Lower {label} ({style_val} out of 5 vs priority {user_val})")

            weighted_fit += weight * fit

        base_score = 40.0 * (weighted_fit / total_weight) if total_weight > 0 else 28.0

        # Guard against recommending overly complex architectures when simplicity is critical
        simplicity_priority = int(qa.get("simplicity", 3))
        if simplicity_priority >= 4 and caps["simplicity"] <= 2:
            penalty = 7.0 if simplicity_priority == 5 else 4.5
            base_score -= penalty
            gaps_noted.append("High architectural complexity conflicts with high simplicity priority")

        # Reward standout specialized strengths when user explicitly sets maximum priority
        if int(qa.get("extensibility", 3)) == 5 and caps["extensibility"] == 5:
            base_score += 4.0
        if int(qa.get("faultIsolation", 3)) == 5 and caps["faultIsolation"] == 5:
            base_score += 3.5
        if int(qa.get("consistency", 3)) == 5 and caps["consistency"] == 5:
            base_score += 3.0
        if int(qa.get("performance", 3)) == 5 and caps["performance"] == 5:
            base_score += 3.5

        return base_score, strengths_matched, gaps_noted

    def _score_constraints(
        self, style: Dict[str, Any], req: Dict[str, Any]
    ) -> Tuple[float, List[str], List[str]]:
        """Score team, budget, skill, traffic, and domain compatibility out of 35 points."""
        team_size = req.get("teamSize", "small")
        budget = req.get("budget", "low")
        skill = req.get("teamSkill", "intermediate")
        traffic = req.get("trafficPattern", "steady")
        domain = req.get("domain", "General SaaS")

        t_score = style["teamFit"].get(team_size, 3) / 5.0 * 10.0
        b_score = style["budgetFit"].get(budget, 3) / 5.0 * 8.0
        s_score = style["skillFit"].get(skill, 3) / 5.0 * 6.0
        tr_score = style["trafficFit"].get(traffic, 3) / 5.0 * 6.0
        d_score = style["domainFit"].get(domain, 3) / 5.0 * 5.0

        total = t_score + b_score + s_score + tr_score + d_score
        positives: List[str] = []
        penalties: List[str] = []

        style_id = style["styleId"]

        if style["teamFit"].get(team_size, 3) >= 4:
            positives.append(f"Well matched to {team_size} team capacity")
        if style["budgetFit"].get(budget, 3) >= 4:
            positives.append(f"Aligned with {budget} budget level")
        if style["trafficFit"].get(traffic, 3) >= 5:
            positives.append(f"Ideal fit for {traffic.replace('_', ' ')} traffic")
        if style["domainFit"].get(domain, 3) >= 5:
            positives.append(f"Proven fit for {domain}")

        # Critical anti bias guardrails (Task 10: prevent Microservices / Space Based bias on small teams)
        if team_size == "small" and style_id in ("microservices", "space_based"):
            total -= 16.0
            penalties.append("Small team of 1 to 3 engineers cannot sustain distributed operational overhead")
        if budget == "low" and style_id in ("microservices", "space_based"):
            total -= 12.0
            penalties.append("Low budget cannot absorb cluster orchestration and multi node infrastructure cost")
        if skill == "junior" and style_id in ("microservices", "space_based", "hexagonal_architecture", "event_driven"):
            total -= 10.0
            penalties.append("Steep distributed systems or domain modeling learning curve for junior team")
        if team_size == "large" and int(req.get("qualityAttributes", {}).get("faultIsolation", 3)) >= 4:
            if style_id in ("layered_architecture", "modular_monolith"):
                total -= 10.0
                penalties.append("Single deployable unit creates deployment bottlenecks for large multi squad teams")
        if traffic == "extreme_peak" and style_id == "layered_architecture":
            total -= 12.0
            penalties.append("Classic layered monolith bottlenecks on central database under extreme concurrency")
        if traffic == "batch" and style_id == "jamstack_edge":
            total -= 14.0
            penalties.append("Static edge rendering does not fit batch data transformation pipelines")

        return total, positives, penalties

    def _score_nlp_signals(
        self, style: Dict[str, Any], req: Dict[str, Any]
    ) -> Tuple[float, List[str], List[str]]:
        """Extract positive domain intents and negated exclusions from free text."""
        followups = " ".join(req.get("followUpHistory", []))
        combined_text = " ".join(
            [
                req.get("redactedNeeds") or req.get("functionalNeeds", ""),
                req.get("redactedConstraints") or req.get("technicalConstraints", ""),
                followups,
            ]
        )
        normalized, tokens = self._normalize_tokens(combined_text)

        bonus = 0.0
        matched_signals: List[str] = []
        excluded_signals: List[str] = []
        style_id = style["styleId"]

        for kw in style.get("positiveKeywords", []):
            kw_tokens = kw.lower().split()
            pos_hit, neg_hit = self._phrase_negated(tokens, kw_tokens)
            if pos_hit:
                bonus += 4.5
                matched_signals.append(kw)
            if neg_hit:
                bonus -= 16.0
                excluded_signals.append(f"Excluded by user constraint against {kw}")

        for neg_kw in style.get("negativeKeywords", []):
            kw_tokens = neg_kw.lower().split()
            _, neg_hit = self._phrase_negated(tokens, kw_tokens)
            if neg_hit:
                bonus -= 16.0
                excluded_signals.append(f"Penalized due to constraint avoiding {neg_kw}")

        # Cross cutting latency / operational intent checks
        if any(phrase in normalized for phrase in ("avoid cold start", "no cold start", "sub 20ms", "sub 50ms", "ultra low latency")):
            if style_id == "serverless":
                bonus -= 16.0
                excluded_signals.append("Serverless cold start latency conflicts with strict latency requirement")

        if any(phrase in normalized for phrase in ("single host", "single server", "single environment", "single hosting")):
            if style_id in ("modular_monolith", "layered_architecture"):
                bonus += 5.0
                matched_signals.append("single hosting environment")
            elif style_id == "microservices":
                bonus -= 14.0
                excluded_signals.append("Microservices conflicts with single hosting environment constraint")

        if any(phrase in normalized for phrase in ("long running", "heavy batch", "video encoding", "etl")):
            if style_id == "serverless":
                bonus -= 12.0
                excluded_signals.append("Execution time limits make Serverless poor for long running jobs")

        capped_bonus = min(22.0, bonus) if bonus > 0 else bonus
        return capped_bonus, matched_signals[:4], excluded_signals[:3]

    def attach_citations(self, style: Dict[str, Any]) -> Dict[str, str]:
        """Return mandatory citation object per NFR 01."""
        return {
            "styleId": style["styleId"],
            "styleName": style["styleName"],
            "literatureSource": strip_hyphens(style["literatureSource"]),
            "reviewDate": strip_hyphens(style["reviewDate"]),
        }

    def match_patterns(
        self, req: Dict[str, Any], patterns: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Score every curated style in KB and return ranked list with grounded rationale."""
        scored_results: List[Dict[str, Any]] = []

        for style in patterns:
            qa_score, qa_strengths, qa_gaps = self._score_quality_attributes(
                style, req.get("qualityAttributes", {})
            )
            con_score, con_positives, con_penalties = self._score_constraints(style, req)
            nlp_score, matched_kw, excluded_kw = self._score_nlp_signals(style, req)

            raw_score = qa_score + con_score + nlp_score
            # Map raw score cleanly onto a calibrated 20 to 98 percentage scale
            calibrated = max(18, min(98, round((raw_score / 96.0) * 95.0)))

            evidence_reasons = []
            for item in con_positives[:2]:
                evidence_reasons.append(strip_hyphens(item))
            for item in qa_strengths[:2]:
                evidence_reasons.append(strip_hyphens(item))
            if matched_kw:
                evidence_reasons.append(
                    f"Matched requirement signals: {', '.join(matched_kw)}"
                )

            cautions = [strip_hyphens(x) for x in (con_penalties + qa_gaps + excluded_kw)]

            rationale_parts = [strip_hyphens(style["summary"])]
            if evidence_reasons:
                rationale_parts.append("Key fit drivers: " + "; ".join(evidence_reasons) + ".")
            if cautions:
                rationale_parts.append("Primary cautions: " + "; ".join(cautions[:2]) + ".")

            confidence = "High" if calibrated >= 78 else ("Moderate" if calibrated >= 60 else "Low")

            scored_results.append(
                {
                    "styleId": style["styleId"],
                    "styleName": strip_hyphens(style["styleName"]),
                    "shortTag": strip_hyphens(style["shortTag"]),
                    "matchScore": calibrated,
                    "rawScore": round(raw_score, 2),
                    "confidence": confidence,
                    "rationale": strip_hyphens(" ".join(rationale_parts)),
                    "fitDrivers": evidence_reasons,
                    "cautions": cautions,
                    "strengths": [strip_hyphens(s) for s in style["strengths"]],
                    "weaknesses": [strip_hyphens(w) for w in style["weaknesses"]],
                    "tradeoffs": {k: strip_hyphens(v) for k, v in style["tradeoffs"].items()},
                    "curatedStacks": [
                        {k: strip_hyphens(v) for k, v in st.items()}
                        for st in style["curatedStacks"]
                    ],
                    "diagramNodes": style["diagramNodes"],
                    "citation": self.attach_citations(style),
                }
            )

        scored_results.sort(key=lambda item: item["rawScore"], reverse=True)
        return scored_results


class KBRetrievalService:
    """Retrieves grounded architectural styles from InMemoryKBCache backed by SQLite."""

    def __init__(self, kb_repo: KnowledgeBaseRepository) -> None:
        self.kb_repo = kb_repo
        self.kb_cache = InMemoryKBCache()
        self.matcher = AttributeGroundingMatcher()
        self.refresh_cache()

    def refresh_cache(self) -> None:
        patterns = self.kb_repo.get_all_patterns()
        self.kb_cache.update_cache(patterns)

    def retrieve_all_patterns(self) -> List[Dict[str, Any]]:
        if not self.kb_cache.is_populated():
            self.refresh_cache()
        return self.kb_cache.get_patterns()

    def retrieve_grounding(self, req: Dict[str, Any]) -> Dict[str, Any]:
        start = time.perf_counter()
        patterns = self.retrieve_all_patterns()
        ranked = self.matcher.match_patterns(req, patterns)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
        return {
            "rankedStyles": ranked,
            "kbCount": len(patterns),
            "kbLatencyMs": elapsed_ms,
        }


def apply_follow_up_refinement(
    req: Dict[str, Any], follow_up_question: str, kb_patterns: List[Dict[str, Any]]
) -> Tuple[Dict[str, Any], str]:
    """Parse a user follow up message to refine constraints or answer comparisons."""
    updated = dict(req)
    updated["qualityAttributes"] = dict(req.get("qualityAttributes", {}))
    history = list(req.get("followUpHistory", []))
    history.append(follow_up_question)
    updated["followUpHistory"] = history

    q_lower = re.sub(r"[^a-z0-9\s]", " ", follow_up_question.lower())
    changes: List[str] = []

    # Detect team size updates
    if any(p in q_lower for p in ("20 engineers", "25 engineers", "30 engineers", "40 engineers", "50 engineers", "large team", "multiple squads", "5 squads", "6 squads", "grew to")):
        updated["teamSize"] = "large"
        updated["qualityAttributes"]["faultIsolation"] = max(4, updated["qualityAttributes"].get("faultIsolation", 3))
        updated["qualityAttributes"]["scalability"] = max(4, updated["qualityAttributes"].get("scalability", 3))
        updated["qualityAttributes"]["simplicity"] = min(2, updated["qualityAttributes"].get("simplicity", 3))
        changes.append("Updated team size to Large (20 plus engineers) and raised scalability and fault isolation priority")
    elif any(p in q_lower for p in ("small team", "two students", "2 developers", "solo")):
        updated["teamSize"] = "small"
        updated["qualityAttributes"]["simplicity"] = max(4, updated["qualityAttributes"].get("simplicity", 3))
        changes.append("Updated team size to Small (1 to 3 engineers) and prioritized simplicity")

    # Detect budget shifts
    if any(p in q_lower for p in ("tight budget", "low budget", "reduce cost", "cheaper", "save money")):
        updated["budget"] = "low"
        changes.append("Adjusted budget constraint to Low")
    elif any(p in q_lower for p in ("high budget", "enterprise budget", "series b", "generous budget")):
        updated["budget"] = "high"
        changes.append("Adjusted budget constraint to High")

    # Detect traffic shifts
    if any(p in q_lower for p in ("spiky", "bursty", "unpredictable")):
        updated["trafficPattern"] = "spiky"
        changes.append("Updated traffic pattern to Spiky")
    elif any(p in q_lower for p in ("streaming", "iot", "telemetry", "kafka")):
        updated["trafficPattern"] = "streaming"
        changes.append("Updated traffic pattern to Streaming")
    elif any(p in q_lower for p in ("flash sale", "extreme concurrency", "ticketing", "bidding")):
        updated["trafficPattern"] = "extreme_peak"
        updated["qualityAttributes"]["performance"] = 5
        changes.append("Updated traffic pattern to Extreme Peak and set performance priority to 5")
    elif any(p in q_lower for p in ("batch", "etl", "pipeline")):
        updated["trafficPattern"] = "batch"
        changes.append("Updated traffic pattern to Batch")

    # Detect quality focus shifts
    if any(p in q_lower for p in ("plugin", "plugins", "extensible", "marketplace")):
        updated["qualityAttributes"]["extensibility"] = 5
        changes.append("Raised Extensibility priority to 5")
    if any(p in q_lower for p in ("strict latency", "sub 20ms", "no cold start", "avoid cold start")):
        updated["qualityAttributes"]["performance"] = 5
        changes.append("Raised Performance priority to 5 and noted cold start restriction")
    if any(p in q_lower for p in ("compliance", "audit", "swappable", "testability", "acid")):
        updated["qualityAttributes"]["security"] = max(4, updated["qualityAttributes"].get("security", 3))
        updated["qualityAttributes"]["consistency"] = 5
        changes.append("Raised Security and Data Consistency priority")
    if any(p in q_lower for p in ("independent deploy", "deploy independently", "polyglot")):
        updated["qualityAttributes"]["faultIsolation"] = 5
        updated["qualityAttributes"]["scalability"] = 5
        updated["qualityAttributes"]["simplicity"] = min(2, updated["qualityAttributes"].get("simplicity", 3))
        changes.append("Prioritized independent deployability and fault isolation")

    # Build grounded summary message
    if changes:
        summary = "Refined requirements based on your follow up: " + "; ".join(changes) + "."
    else:
        summary = "Incorporated your follow up context into the grounded architecture evaluation."

    return updated, strip_hyphens(summary)
