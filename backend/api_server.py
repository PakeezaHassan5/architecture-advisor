"""REST API Controller and Static Frontend Server (Application Tier Entry Point)."""

import json
import mimetypes
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from backend.auth import SESSION_COOKIE, SESSION_TTL_HOURS, AuthService
from backend.config import BASE_DIR, FRONTEND_DIR, HOST, PORT
from backend.kb_data import PRESET_SCENARIOS
from backend.metrics import METRICS
from backend.orchestrator import RecommendationOrchestrator

PIPELINE_REPORT = BASE_DIR / "reports" / "pipeline_run.json"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
}

# Endpoints that work without an account
PUBLIC_API = {
    "/api/health",
    "/api/metrics",
    "/api/kb",
    "/api/presets",
    "/api/pipeline/latest",
    "/api/auth/me",
    "/api/auth/login",
    "/api/auth/signup",
    "/api/auth/logout",
    "/api/preview",
}


class RestApiController(BaseHTTPRequestHandler):
    """Single HTTP REST entry point delegating to RecommendationOrchestrator and services."""

    orchestrator: RecommendationOrchestrator = None  # Injected at server startup
    auth: AuthService = None
    secure_cookies: bool = False
    server_version = "AdvisorHTTP/1.0"
    sys_version = ""

    # ----- plumbing ---------------------------------------------------
    def log_message(self, format: str, *args: Any) -> None:
        print(f"[HTTP] {self.address_string()} {format % args}")

    def _begin(self) -> None:
        self._t0 = time.perf_counter()
        self._status = 200
        self._extra_headers = []

    def _finish(self) -> None:
        latency = (time.perf_counter() - getattr(self, "_t0", time.perf_counter())) * 1000.0
        METRICS.observe(urlparse(self.path).path, self._status, latency)

    def _write(self, status: int, content_type: str, data: bytes, extra: Optional[Dict[str, str]] = None) -> None:
        self._status = int(status)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        for k, v in self._extra_headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._write(status, "application/json; charset=utf-8", body, {"Cache-Control": "no-store"})

    def _send_bytes(self, status: int, content_type: str, data: bytes, filename: str = "") -> None:
        extra = {"Content-Disposition": f'attachment; filename="{filename}"'} if filename else {}
        self._write(status, content_type, data, extra)

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (FRONTEND_DIR / clean).resolve()
        if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.is_file():
            target = (FRONTEND_DIR / "index.html").resolve()
        mime, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            mime = "text/javascript; charset=utf-8"
        content = target.read_bytes()
        self._write(HTTPStatus.OK, mime or "text/html; charset=utf-8", content, {"Cache-Control": "no-cache"})

    # ----- auth helpers -----------------------------------------------
    def _token(self) -> str:
        raw = self.headers.get("Cookie", "")
        if not raw:
            return ""
        jar = SimpleCookie()
        try:
            jar.load(raw)
        except Exception:
            return ""
        morsel = jar.get(SESSION_COOKIE)
        return morsel.value if morsel else ""

    def _current_user(self) -> Optional[Dict[str, Any]]:
        return self.auth.resolve_token(self._token())

    def _set_session_cookie(self, token: str, clear: bool = False) -> None:
        max_age = 0 if clear else SESSION_TTL_HOURS * 3600
        value = "" if clear else token
        cookie = f"{SESSION_COOKIE}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}"
        if self.secure_cookies:
            cookie += "; Secure"
        self._extra_headers.append(("Set-Cookie", cookie))

    def _require_user(self, path: str) -> Optional[Dict[str, Any]]:
        if path in PUBLIC_API:
            return {}
        user = self._current_user()
        if not user:
            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "errors": ["Please log in to continue."]})
            return None
        return user

    def _owned_recommendation(self, rec_id: str, user: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        rec = self.orchestrator.rec_repo.get_by_id(rec_id)
        if not rec or rec["sessionId"] != user["userId"]:
            self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "errors": ["Recommendation not found."]})
            return None
        return rec

    # ----- GET --------------------------------------------------------
    def do_GET(self) -> None:
        self._begin()
        try:
            self._handle_get()
        except Exception as exc:  # pragma: no cover, defensive
            print(f"[ERROR] {exc!r}")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "errors": ["Internal server error."]})
        finally:
            self._finish()

    def _handle_get(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/metrics":
            self._write(HTTPStatus.OK, "text/plain; version=0.0.4", METRICS.prometheus().encode("utf-8"))
            return

        if not path.startswith("/api/"):
            self._serve_static(path)
            return

        user = self._require_user(path)
        if user is None:
            return

        if path == "/api/health":
            quota = self.orchestrator.llm_service.quota_mgr.check_budget()
            kb_count = len(self.orchestrator.kb_retrieval.retrieve_all_patterns())
            snap = METRICS.snapshot()
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "healthy",
                    "version": snap["version"],
                    "gitSha": snap["gitSha"],
                    "environment": snap["environment"],
                    "uptimeSeconds": snap["uptimeSeconds"],
                    "kbStylesLoaded": kb_count,
                    "quota": quota,
                },
            )
            return

        if path == "/api/metrics":
            self._send_json(HTTPStatus.OK, METRICS.snapshot())
            return

        if path == "/api/pipeline/latest":
            if PIPELINE_REPORT.is_file():
                self._send_json(HTTPStatus.OK, json.loads(PIPELINE_REPORT.read_text(encoding="utf-8")))
            else:
                self._send_json(HTTPStatus.OK, {"available": False})
            return

        if path == "/api/auth/me":
            me = self._current_user()
            if not me:
                self._send_json(HTTPStatus.OK, {"authenticated": False})
                return
            self._send_json(
                HTTPStatus.OK,
                {"authenticated": True, "user": me, "stats": self.auth.user_stats(me["userId"])},
            )
            return

        if path == "/api/kb":
            patterns = self.orchestrator.kb_retrieval.retrieve_all_patterns()
            self._send_json(HTTPStatus.OK, {"patterns": patterns})
            return

        if path == "/api/presets":
            self._send_json(HTTPStatus.OK, {"presets": PRESET_SCENARIOS})
            return

        if path == "/api/history":
            history = self.orchestrator.rec_repo.get_history_by_session(user["userId"])
            self._send_json(HTTPStatus.OK, {"history": history})
            return

        if path.startswith("/api/recommendation/"):
            rec_id = path.split("/api/recommendation/", 1)[1].strip("/")
            rec = self._owned_recommendation(rec_id, user)
            if rec:
                self._send_json(HTTPStatus.OK, rec)
            return

        if path.startswith("/api/export/"):
            rec_id = path.split("/api/export/", 1)[1].strip("/")
            fmt = query.get("format", ["markdown"])[0].lower()
            rec = self._owned_recommendation(rec_id, user)
            if not rec:
                return
            if fmt == "pdf":
                pdf_bytes = self.orchestrator.export_service.export_pdf(rec_id, rec["report"])
                self._send_bytes(HTTPStatus.OK, "application/pdf", pdf_bytes, f"Architecture_Report_{rec_id}.pdf")
            else:
                md_text = self.orchestrator.export_service.export_markdown(rec_id, rec["report"])
                self._send_bytes(
                    HTTPStatus.OK,
                    "text/markdown; charset=utf-8",
                    md_text.encode("utf-8"),
                    f"Architecture_Report_{rec_id}.md",
                )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "errors": ["Unknown API endpoint."]})

    # ----- POST -------------------------------------------------------
    def do_POST(self) -> None:
        self._begin()
        try:
            self._handle_post()
        except Exception as exc:  # pragma: no cover, defensive
            print(f"[ERROR] {exc!r}")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "errors": ["Internal server error."]})
        finally:
            self._finish()

    def _handle_post(self) -> None:
        path = urlparse(self.path).path

        # Always drain the request body first, so early rejections never leave
        # unread bytes on the socket (which resets the connection on some OSes).
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > 1_000_000:
            self.close_connection = True
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "errors": ["Request body too large."]})
            return
        raw = self.rfile.read(length) if length else b""

        # CSRF defence: state changing calls must be same origin JSON
        if "application/json" not in self.headers.get("Content-Type", ""):
            self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"ok": False, "errors": ["JSON body required."]})
            return

        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
            if not isinstance(body, dict):
                body = {}
        except Exception:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "errors": ["Malformed JSON payload."]})
            return

        if path == "/api/auth/signup":
            result = self.auth.sign_up(
                body.get("fullName", ""), body.get("email", ""), body.get("password", ""), body.get("role", "")
            )
            if not result["ok"]:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "errors": result["errors"]})
                return
            self._set_session_cookie(result["token"])
            self._send_json(HTTPStatus.CREATED, {"ok": True, "user": result["user"]})
            return

        if path == "/api/auth/login":
            result = self.auth.login(body.get("email", ""), body.get("password", ""), self.client_address[0])
            if not result["ok"]:
                self._send_json(result.get("status", 401), {"ok": False, "errors": result["errors"]})
                return
            self._set_session_cookie(result["token"])
            self._send_json(HTTPStatus.OK, {"ok": True, "user": result["user"]})
            return

        if path == "/api/auth/logout":
            self.auth.logout(self._token())
            self._set_session_cookie("", clear=True)
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if path == "/api/preview":
            # Public landing page demo: preset scenarios only, nothing is persisted
            preset = next((p for p in PRESET_SCENARIOS if p["id"] == body.get("presetId")), None)
            if not preset:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "errors": ["Unknown demo scenario."]})
                return
            sanitized = self.orchestrator.sanitizer.validate_request_payload(preset)["sanitized"]
            grounding = self.orchestrator.kb_retrieval.retrieve_grounding(sanitized)
            top = [
                {
                    "styleName": s["styleName"],
                    "shortTag": s["shortTag"],
                    "matchScore": s["matchScore"],
                    "confidence": s["confidence"],
                    "fitDrivers": s["fitDrivers"][:3],
                }
                for s in grounding["rankedStyles"][:3]
            ]
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "scenario": {k: preset[k] for k in ("label", "systemName", "domain", "teamSize", "budget", "trafficPattern")},
                    "top": top,
                    "kbLatencyMs": grounding["kbLatencyMs"],
                },
            )
            return

        user = self._require_user(path)
        if user is None:
            return
        owner = user["userId"]

        if path == "/api/recommend":
            result = self.orchestrator.process_recommendation(owner, body)
            self._send_json(HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_REQUEST, result)
            return

        if path == "/api/followup":
            req_id = str(body.get("reqId") or "")
            existing = self.orchestrator.req_repo.get_by_id(req_id)
            if not existing or existing["sessionId"] != owner:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "errors": ["Original requirement session was not found."]})
                return
            result = self.orchestrator.process_follow_up(owner, req_id, str(body.get("question") or ""))
            self._send_json(HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_REQUEST, result)
            return

        if path == "/api/feedback":
            rec_id = str(body.get("recId") or "")
            if not rec_id or not self._owned_recommendation(rec_id, user):
                if not rec_id:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "errors": ["Recommendation ID is required."]})
                return
            feedback_id = self.orchestrator.feedback_service.save_rating(
                rec_id, body.get("rating", 5), body.get("clarityRating"), str(body.get("comments") or "")
            )
            self._send_json(HTTPStatus.OK, {"ok": True, "feedbackId": feedback_id})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "errors": ["Unknown API endpoint."]})


def create_server(
    host: str = HOST,
    port: int = PORT,
    orchestrator: RecommendationOrchestrator = None,
    secure_cookies: bool = False,
) -> ThreadingHTTPServer:
    """Create configured HTTP server instance."""
    orch = orchestrator or RecommendationOrchestrator()

    class BoundController(RestApiController):
        pass

    BoundController.orchestrator = orch
    BoundController.auth = AuthService(orch.db)
    BoundController.secure_cookies = secure_cookies
    return ThreadingHTTPServer((host, port), BoundController)


def run_server() -> None:
    import os

    server = create_server(secure_cookies=os.environ.get("ADVISOR_SECURE_COOKIES") == "1")
    print(f"AI Architecture Advisor running at http://{HOST}:{PORT}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down AI Architecture Advisor...")
        server.server_close()
