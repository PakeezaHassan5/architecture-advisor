"""HTTP integration tests for authentication, ownership checks and ops endpoints."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from backend.api_server import create_server
from backend.data_tier import DatabaseManager
from backend.kb_data import PRESET_SCENARIOS
from backend.orchestrator import RecommendationOrchestrator


class Client:
    def __init__(self, port: int) -> None:
        self.port = port
        self.cookie = ""

    def call(self, method: str, path: str, body=None, content_type: str = "application/json"):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {}
        payload = None
        if body is not None:
            payload = json.dumps(body)
            headers["Content-Type"] = content_type
        if self.cookie:
            headers["Cookie"] = self.cookie
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        set_cookie = resp.getheader("Set-Cookie")
        if set_cookie:
            self.cookie = set_cookie.split(";", 1)[0]
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            data = raw
        conn.close()
        return resp.status, data, hdrs


class AuthApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        db = DatabaseManager(db_path=Path(cls.tmp.name) / "api.db")
        cls.server = create_server("127.0.0.1", 0, RecommendationOrchestrator(db=db))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def _signup(self, email: str) -> Client:
        c = Client(self.port)
        status, data, hdrs = c.call(
            "POST", "/api/auth/signup", {"fullName": "Test User", "email": email, "password": "Passw0rdOk"}
        )
        self.assertEqual(status, 201, data)
        self.assertIn("HttpOnly", hdrs["set-cookie"])
        self.assertIn("SameSite=Strict", hdrs["set-cookie"])
        return c

    def test_01_public_endpoints_and_security_headers(self) -> None:
        c = Client(self.port)
        status, data, hdrs = c.call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(hdrs["x-frame-options"], "DENY")
        self.assertIn("default-src 'self'", hdrs["content-security-policy"])
        status, data, _ = c.call("GET", "/api/metrics")
        self.assertIn("latencyMs", data)

    def test_02_protected_endpoints_require_login(self) -> None:
        c = Client(self.port)
        status, _, _ = c.call("GET", "/api/history")
        self.assertEqual(status, 401)
        status, _, _ = c.call("POST", "/api/recommend", PRESET_SCENARIOS[0])
        self.assertEqual(status, 401)

    def test_03_signup_validation(self) -> None:
        c = Client(self.port)
        status, data, _ = c.call("POST", "/api/auth/signup", {"fullName": "A", "email": "bad", "password": "short"})
        self.assertEqual(status, 400)
        self.assertGreaterEqual(len(data["errors"]), 3)

    def test_04_signup_login_logout_cycle(self) -> None:
        c = self._signup("cycle@example.test")
        status, data, _ = c.call("GET", "/api/auth/me")
        self.assertTrue(data["authenticated"])
        self.assertEqual(data["user"]["email"], "cycle@example.test")

        dup = Client(self.port)
        status, data, _ = dup.call(
            "POST", "/api/auth/signup", {"fullName": "Dup", "email": "cycle@example.test", "password": "Passw0rdOk"}
        )
        self.assertEqual(status, 400)

        c.call("POST", "/api/auth/logout", {})
        status, data, _ = c.call("GET", "/api/auth/me")
        self.assertFalse(data["authenticated"])

        status, _, _ = c.call("POST", "/api/auth/login", {"email": "cycle@example.test", "password": "wrong"})
        self.assertEqual(status, 401)
        status, data, _ = c.call("POST", "/api/auth/login", {"email": "CYCLE@example.test", "password": "Passw0rdOk"})
        self.assertEqual(status, 200)
        self.assertTrue(c.call("GET", "/api/auth/me")[1]["authenticated"])

    def test_05_brute_force_lockout(self) -> None:
        self._signup("lock@example.test")
        c = Client(self.port)
        for _ in range(5):
            c.call("POST", "/api/auth/login", {"email": "lock@example.test", "password": "nope"})
        status, _, _ = c.call("POST", "/api/auth/login", {"email": "lock@example.test", "password": "Passw0rdOk"})
        self.assertEqual(status, 429)

    def test_06_recommendations_are_private_to_owner(self) -> None:
        owner = self._signup("owner@example.test")
        status, data, _ = owner.call("POST", "/api/recommend", PRESET_SCENARIOS[0])
        self.assertEqual(status, 200)
        rec_id = data["recId"]
        self.assertEqual(len(owner.call("GET", "/api/history")[1]["history"]), 1)

        intruder = self._signup("intruder@example.test")
        self.assertEqual(intruder.call("GET", f"/api/recommendation/{rec_id}")[0], 404)
        self.assertEqual(intruder.call("GET", f"/api/export/{rec_id}?format=markdown")[0], 404)
        self.assertEqual(intruder.call("GET", "/api/history")[1]["history"], [])

        status, body, hdrs = owner.call("GET", f"/api/export/{rec_id}?format=pdf")
        self.assertEqual(status, 200)
        self.assertEqual(hdrs["content-type"], "application/pdf")

    def test_07_csrf_requires_json_content_type(self) -> None:
        c = self._signup("csrf@example.test")
        status, _, _ = c.call("POST", "/api/recommend", PRESET_SCENARIOS[0], content_type="text/plain")
        self.assertEqual(status, 415)

    def test_08_public_preview_demo(self) -> None:
        c = Client(self.port)
        status, data, _ = c.call("POST", "/api/preview", {"presetId": "assignment_advisor"})
        self.assertEqual(status, 200)
        self.assertEqual(data["top"][0]["styleName"], "Modular Monolith")
        self.assertEqual(len(data["top"]), 3)
        status, _, _ = c.call("POST", "/api/preview", {"presetId": "nope"})
        self.assertEqual(status, 400)

    def test_09_site_routes_serve_spa(self) -> None:
        c = Client(self.port)
        for route in ("/", "/styles", "/platform", "/login", "/signup", "/app", "/app/history"):
            status, body, hdrs = c.call("GET", route)
            self.assertEqual(status, 200, route)
            self.assertIn("text/html", hdrs["content-type"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
