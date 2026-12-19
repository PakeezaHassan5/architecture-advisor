"""Data Tier and Repository Layer using SQLite.

Implements save first persistence (NFR 07), seeded knowledge base storage (NFR 09),
feedback logging (NFR 10), and persistent LLM usage tracking (NFR 08).
"""

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import DB_PATH
from backend.kb_data import CURATED_STYLES


def utc_now_iso() -> str:
    """Return a readable UTC timestamp without hyphens."""
    return datetime.now(timezone.utc).strftime("%Y/%m/%d %H:%M:%S UTC")


class DatabaseManager:
    """Thread safe SQLite connection and schema manager."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    @contextmanager
    def connection(self):
        with self._lock:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS kb_patterns (
                    pattern_id TEXT PRIMARY KEY,
                    style_name TEXT NOT NULL,
                    literature_source TEXT NOT NULL,
                    review_date TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS requirements (
                    req_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    system_name TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    functional_needs TEXT NOT NULL,
                    nfr_attributes_json TEXT NOT NULL,
                    constraints_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS recommendations (
                    rec_id TEXT PRIMARY KEY,
                    req_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    candidate_styles_json TEXT NOT NULL,
                    trade_offs_json TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    prompt_version TEXT NOT NULL,
                    cache_hit INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (req_id) REFERENCES requirements(req_id)
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    feedback_id TEXT PRIMARY KEY,
                    rec_id TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    clarity_rating INTEGER,
                    comments TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (rec_id) REFERENCES recommendations(rec_id)
                );

                CREATE TABLE IF NOT EXISTS usage_logs (
                    log_id TEXT PRIMARY KEY,
                    rec_id TEXT,
                    provider TEXT NOT NULL,
                    estimated_cost_usd REAL NOT NULL,
                    latency_ms REAL NOT NULL,
                    cache_hit INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )
            self._seed_kb(conn)

    def _seed_kb(self, conn: sqlite3.Connection) -> None:
        count = conn.execute("SELECT COUNT(*) FROM kb_patterns").fetchone()[0]
        if count == 0:
            now = utc_now_iso()
            for item in CURATED_STYLES:
                conn.execute(
                    """
                    INSERT INTO kb_patterns (
                        pattern_id, style_name, literature_source, review_date, payload_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["styleId"],
                        item["styleName"],
                        item["literatureSource"],
                        item["reviewDate"],
                        json.dumps(item),
                        now,
                    ),
                )


class KnowledgeBaseRepository:
    """Repository for reading and updating curated architectural patterns."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_all_patterns(self) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT payload_json FROM kb_patterns ORDER BY style_name").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]


class RequirementsRepository:
    """Repository implementing save first requirement persistence."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def save_requirements_first(self, session_id: str, req_data: Dict[str, Any]) -> str:
        req_id = f"REQ_{uuid.uuid4().hex[:10].upper()}"
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO requirements (
                    req_id, session_id, system_name, domain, functional_needs,
                    nfr_attributes_json, constraints_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    req_id,
                    session_id,
                    req_data["systemName"],
                    req_data["domain"],
                    req_data["functionalNeeds"],
                    json.dumps(req_data["qualityAttributes"]),
                    json.dumps(
                        {
                            "teamSize": req_data["teamSize"],
                            "budget": req_data["budget"],
                            "teamSkill": req_data["teamSkill"],
                            "trafficPattern": req_data["trafficPattern"],
                            "technicalConstraints": req_data.get("technicalConstraints", ""),
                            "followUpHistory": req_data.get("followUpHistory", []),
                        }
                    ),
                    utc_now_iso(),
                ),
            )
        return req_id

    def get_by_id(self, req_id: str) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM requirements WHERE req_id = ?", (req_id,)).fetchone()
            if not row:
                return None
            constraints = json.loads(row["constraints_json"])
            return {
                "reqId": row["req_id"],
                "sessionId": row["session_id"],
                "systemName": row["system_name"],
                "domain": row["domain"],
                "functionalNeeds": row["functional_needs"],
                "qualityAttributes": json.loads(row["nfr_attributes_json"]),
                "teamSize": constraints["teamSize"],
                "budget": constraints["budget"],
                "teamSkill": constraints["teamSkill"],
                "trafficPattern": constraints["trafficPattern"],
                "technicalConstraints": constraints.get("technicalConstraints", ""),
                "followUpHistory": constraints.get("followUpHistory", []),
                "createdAt": row["created_at"],
            }


class RecommendationRepository:
    """Repository storing generated candidate recommendations and session history."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def save_recommendation(
        self,
        req_id: str,
        session_id: str,
        candidate_styles: List[Dict[str, Any]],
        tradeoffs: Dict[str, Any],
        report: Dict[str, Any],
        prompt_version: str,
        cache_hit: bool,
    ) -> str:
        rec_id = f"REC_{uuid.uuid4().hex[:10].upper()}"
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO recommendations (
                    rec_id, req_id, session_id, candidate_styles_json,
                    trade_offs_json, report_json, prompt_version, cache_hit, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec_id,
                    req_id,
                    session_id,
                    json.dumps(candidate_styles),
                    json.dumps(tradeoffs),
                    json.dumps(report),
                    prompt_version,
                    1 if cache_hit else 0,
                    utc_now_iso(),
                ),
            )
        return rec_id

    def get_by_id(self, rec_id: str) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM recommendations WHERE rec_id = ?", (rec_id,)).fetchone()
            if not row:
                return None
            return {
                "recId": row["rec_id"],
                "reqId": row["req_id"],
                "sessionId": row["session_id"],
                "candidateStyles": json.loads(row["candidate_styles_json"]),
                "tradeoffs": json.loads(row["trade_offs_json"]),
                "report": json.loads(row["report_json"]),
                "promptVersion": row["prompt_version"],
                "cacheHit": bool(row["cache_hit"]),
                "createdAt": row["created_at"],
            }

    def get_history_by_session(self, session_id: str) -> List[Dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT r.rec_id, r.req_id, r.created_at, r.cache_hit, q.system_name, q.domain, r.candidate_styles_json
                FROM recommendations r
                JOIN requirements q ON r.req_id = q.req_id
                WHERE r.session_id = ?
                ORDER BY r.rowid DESC
                LIMIT 15
                """,
                (session_id,),
            ).fetchall()
            history = []
            for row in rows:
                candidates = json.loads(row["candidate_styles_json"])
                top_style = candidates[0]["styleName"] if candidates else "Pending"
                top_score = candidates[0]["matchScore"] if candidates else 0
                history.append(
                    {
                        "recId": row["rec_id"],
                        "reqId": row["req_id"],
                        "systemName": row["system_name"],
                        "domain": row["domain"],
                        "topStyle": top_style,
                        "topScore": top_score,
                        "cacheHit": bool(row["cache_hit"]),
                        "createdAt": row["created_at"],
                    }
                )
            return history


class FeedbackRepository:
    """Repository persisting user clarity and helpfulness ratings (NFR 03, NFR 10)."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def save_rating(
        self, rec_id: str, rating: int, clarity_rating: Optional[int], comments: str
    ) -> str:
        feedback_id = f"FDB_{uuid.uuid4().hex[:10].upper()}"
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO feedback (feedback_id, rec_id, rating, clarity_rating, comments, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (feedback_id, rec_id, rating, clarity_rating, comments, utc_now_iso()),
            )
        return feedback_id


class UsageRepository:
    """Repository persisting API cost and latency logs (NFR 08, NFR 11)."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def log_usage(
        self, rec_id: Optional[str], provider: str, estimated_cost_usd: float, latency_ms: float, cache_hit: bool
    ) -> None:
        log_id = f"LOG_{uuid.uuid4().hex[:10].upper()}"
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO usage_logs (log_id, rec_id, provider, estimated_cost_usd, latency_ms, cache_hit, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (log_id, rec_id, provider, estimated_cost_usd, latency_ms, 1 if cache_hit else 0, utc_now_iso()),
            )

    def get_total_spent_usd(self) -> float:
        with self.db.connection() as conn:
            row = conn.execute("SELECT COALESCE(SUM(estimated_cost_usd), 0.0) AS total FROM usage_logs").fetchone()
            return float(row["total"])
