"""Recommendation Orchestrator and Feedback Service (Class Diagram Core)."""

import re
from typing import Any, Dict, List, Optional

from backend.data_tier import (
    DatabaseManager,
    FeedbackRepository,
    KnowledgeBaseRepository,
    RecommendationRepository,
    RequirementsRepository,
    UsageRepository,
)
from backend.grounding import KBRetrievalService, apply_follow_up_refinement, strip_hyphens
from backend.llm_service import LLMService
from backend.security import InputSanitizer
from backend.synthesis import ComparisonSynthesisEngine, ReportExportService


class FeedbackService:
    """Stores user clarity and usefulness ratings for recommendations (NFR 03, NFR 10)."""

    def __init__(self, feedback_repo: FeedbackRepository) -> None:
        self.repo = feedback_repo

    def save_rating(
        self, rec_id: str, rating: int, clarity_rating: Optional[int], comments: str
    ) -> str:
        rating_clamped = max(1, min(5, int(rating)))
        clarity_clamped = (
            max(1, min(5, int(clarity_rating))) if clarity_rating is not None else None
        )
        return self.repo.save_rating(rec_id, rating_clamped, clarity_clamped, strip_hyphens(comments))


class RecommendationOrchestrator:
    """Coordinates save first persistence, KB grounding, LLM service, and tradeoff synthesis."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self.db = db or DatabaseManager()
        self.kb_repo = KnowledgeBaseRepository(self.db)
        self.req_repo = RequirementsRepository(self.db)
        self.rec_repo = RecommendationRepository(self.db)
        self.feedback_repo = FeedbackRepository(self.db)
        self.usage_repo = UsageRepository(self.db)

        self.sanitizer = InputSanitizer()
        self.kb_retrieval = KBRetrievalService(self.kb_repo)
        self.llm_service = LLMService(self.usage_repo)
        self.synthesis_engine = ComparisonSynthesisEngine()
        self.export_service = ReportExportService()
        self.feedback_service = FeedbackService(self.feedback_repo)

    def _build_analytical_answer(
        self, question: str, ranked_styles: List[Dict[str, Any]]
    ) -> str:
        q_lower = re.sub(r"[^a-z0-9\s]", " ", question.lower())
        top = ranked_styles[0]
        mentioned = None
        for style in ranked_styles:
            name_words = style["styleName"].lower().split()
            if style["styleId"].replace("_", " ") in q_lower or name_words[0] in q_lower:
                mentioned = style
                break

        if mentioned and ("why not" in q_lower or "compare" in q_lower or "instead" in q_lower):
            if mentioned["styleId"] == top["styleId"]:
                return strip_hyphens(
                    f"{mentioned['styleName']} is currently ranked number 1 at {mentioned['matchScore']}% fit. "
                    f"Key drivers: {'; '.join(mentioned['fitDrivers'][:2])}."
                )
            caution_text = (
                "; ".join(mentioned["cautions"][:2])
                if mentioned["cautions"]
                else f"Its weaknesses ({mentioned['weaknesses'][0]}) lower its fit for your constraints."
            )
            return strip_hyphens(
                f"{mentioned['styleName']} scored {mentioned['matchScore']}% compared to {top['styleName']} "
                f"at {top['matchScore']}%. Reason: {caution_text}."
            )
        return ""

    def process_recommendation(
        self, session_id: str, payload: Dict[str, Any], follow_up_note: str = ""
    ) -> Dict[str, Any]:
        validation = self.sanitizer.validate_request_payload(payload)
        if not validation["valid"]:
            return {
                "ok": False,
                "errors": validation["errors"],
                "piiWarnings": validation["piiWarnings"],
            }

        sanitized = validation["sanitized"]
        # Save requirements FIRST before grounding or LLM invocation (NFR 07)
        req_id = self.req_repo.save_requirements_first(session_id, sanitized)

        grounding_result = self.kb_retrieval.retrieve_grounding(sanitized)
        llm_result = self.llm_service.generate_recommendation(sanitized, grounding_result)
        report = self.synthesis_engine.synthesize_report(sanitized, llm_result, follow_up_note=follow_up_note)

        rec_id = self.rec_repo.save_recommendation(
            req_id=req_id,
            session_id=session_id,
            candidate_styles=llm_result["candidates"],
            tradeoffs=report["tradeoffMatrix"],
            report=report,
            prompt_version=llm_result["promptVersion"],
            cache_hit=llm_result["cacheHit"],
        )

        self.usage_repo.log_usage(
            rec_id=rec_id,
            provider=llm_result["providerUsed"],
            estimated_cost_usd=llm_result["estimatedCostUsd"],
            latency_ms=llm_result["latencyMs"],
            cache_hit=llm_result["cacheHit"],
        )

        return {
            "ok": True,
            "reqId": req_id,
            "recId": rec_id,
            "piiWarnings": validation["piiWarnings"],
            "kbLatencyMs": grounding_result["kbLatencyMs"],
            "quota": llm_result["quota"],
            "report": report,
        }

    def process_follow_up(
        self, session_id: str, req_id: str, question: str
    ) -> Dict[str, Any]:
        clean_question = self.sanitizer.sanitize(question)
        if len(clean_question) < 3:
            return {"ok": False, "errors": ["Please enter a valid follow up question or constraint update."]}

        injected, reasons = self.sanitizer.check_injection(clean_question)
        if injected:
            return {"ok": False, "errors": reasons}

        existing = self.req_repo.get_by_id(req_id)
        if not existing:
            return {"ok": False, "errors": ["Original requirement session was not found."]}

        patterns = self.kb_retrieval.retrieve_all_patterns()
        refined_req, change_summary = apply_follow_up_refinement(existing, clean_question, patterns)

        # Peek at updated ranking to craft specific analytical response if user asked "why not X?"
        grounding_preview = self.kb_retrieval.retrieve_grounding(refined_req)
        analytical = self._build_analytical_answer(clean_question, grounding_preview["rankedStyles"])
        combined_note = f"{change_summary} {analytical}".strip()

        return self.process_recommendation(session_id, refined_req, follow_up_note=combined_note)
