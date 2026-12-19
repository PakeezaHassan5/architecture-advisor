"""Authentication service: account sign up, login, and cookie based sessions.

Passwords are hashed with PBKDF2 HMAC SHA256 (per user salt, 200k iterations).
Session tokens are random, stored server side, and sent to the browser in an
HttpOnly SameSite cookie so scripts can never read them (NFR 04).
"""

import hashlib
import hmac
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from backend.data_tier import DatabaseManager, utc_now_iso

PBKDF2_ITERATIONS = 200_000
SESSION_TTL_HOURS = 24 * 7
SESSION_COOKIE = "advisor_token"
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}$")

# Brute force guard: at most MAX_ATTEMPTS failed logins per key inside WINDOW_SECONDS
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 300


def _hash_password(password: str, salt: bytes) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return digest.hex()


class LoginRateLimiter:
    """In memory sliding window limiter for failed login attempts."""

    def __init__(self) -> None:
        self._failures: Dict[str, list] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> list:
        items = [t for t in self._failures.get(key, []) if now - t < WINDOW_SECONDS]
        self._failures[key] = items
        return items

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.time())) >= MAX_ATTEMPTS

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = time.time()
            self._prune(key, now).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


class AuthService:
    """Creates accounts, verifies credentials, and manages session tokens."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.limiter = LoginRateLimiter()
        self._init_schema()

    def _init_schema(self) -> None:
        with self.db.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    role TEXT NOT NULL DEFAULT 'architect',
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_login_at TEXT
                );

                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_epoch REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );
                """
            )

    # ----- validation -------------------------------------------------
    @staticmethod
    def validate_signup(full_name: str, email: str, password: str) -> list:
        errors = []
        if len(full_name.strip()) < 2:
            errors.append("Please enter your full name (at least 2 characters).")
        if len(full_name) > 80:
            errors.append("Full name must be 80 characters or fewer.")
        if not EMAIL_RE.match(email.strip()):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must contain at least 8 characters.")
        elif not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
            errors.append("Password must include at least one letter and one number.")
        if len(password) > 128:
            errors.append("Password must be 128 characters or fewer.")
        return errors

    @staticmethod
    def _public_user(row) -> Dict[str, Any]:
        return {
            "userId": row["user_id"],
            "fullName": row["full_name"],
            "email": row["email"],
            "role": row["role"],
            "createdAt": row["created_at"],
        }

    # ----- account lifecycle ------------------------------------------
    def sign_up(self, full_name: str, email: str, password: str, role: str = "architect") -> Dict[str, Any]:
        full_name = re.sub(r"\s+", " ", str(full_name or "")).strip()
        email = str(email or "").strip().lower()
        password = str(password or "")
        role = role if role in ("architect", "student", "developer", "manager") else "architect"

        errors = self.validate_signup(full_name, email, password)
        if errors:
            return {"ok": False, "errors": errors}

        salt = secrets.token_bytes(16)
        user_id = f"USR_{uuid.uuid4().hex[:10].upper()}"
        with self.db.connection() as conn:
            exists = conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
            if exists:
                return {"ok": False, "errors": ["An account with this email already exists. Please log in."]}
            conn.execute(
                """
                INSERT INTO users (user_id, full_name, email, role, password_hash, password_salt, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, full_name, email, role, _hash_password(password, salt), salt.hex(), utc_now_iso()),
            )
        token = self._create_session(user_id)
        return {"ok": True, "token": token, "user": self.get_user(user_id)}

    def login(self, email: str, password: str, client_key: str = "") -> Dict[str, Any]:
        email = str(email or "").strip().lower()
        password = str(password or "")
        limiter_key = f"{client_key}|{email}"
        if self.limiter.is_blocked(limiter_key):
            return {
                "ok": False,
                "status": 429,
                "errors": ["Too many failed attempts. Please wait five minutes and try again."],
            }

        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        if row:
            candidate = _hash_password(password, bytes.fromhex(row["password_salt"]))
            valid = hmac.compare_digest(candidate, row["password_hash"])
        else:
            # Burn equivalent time so attackers cannot detect which emails exist
            _hash_password(password, b"timing_equalizer")
            valid = False

        if not valid:
            self.limiter.record_failure(limiter_key)
            return {"ok": False, "status": 401, "errors": ["Incorrect email or password."]}

        self.limiter.reset(limiter_key)
        with self.db.connection() as conn:
            conn.execute("UPDATE users SET last_login_at = ? WHERE user_id = ?", (utc_now_iso(), row["user_id"]))
        token = self._create_session(row["user_id"])
        return {"ok": True, "token": token, "user": self._public_user(row)}

    # ----- sessions ---------------------------------------------------
    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _create_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc) + timedelta(hours=SESSION_TTL_HOURS)).timestamp()
        with self.db.connection() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE expires_epoch < ?", (time.time(),))
            conn.execute(
                "INSERT INTO auth_sessions (token_hash, user_id, created_at, expires_epoch) VALUES (?, ?, ?, ?)",
                (self._token_hash(token), user_id, utc_now_iso(), expires),
            )
        return token

    def resolve_token(self, token: str) -> Optional[Dict[str, Any]]:
        if not token:
            return None
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT u.* FROM auth_sessions s JOIN users u ON u.user_id = s.user_id
                WHERE s.token_hash = ? AND s.expires_epoch > ?
                """,
                (self._token_hash(token), time.time()),
            ).fetchone()
            return self._public_user(row) if row else None

    def logout(self, token: str) -> None:
        if not token:
            return
        with self.db.connection() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (self._token_hash(token),))

    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return self._public_user(row) if row else None

    def user_stats(self, user_id: str) -> Dict[str, Any]:
        with self.db.connection() as conn:
            evals = conn.execute(
                "SELECT COUNT(*) FROM recommendations WHERE session_id = ?", (user_id,)
            ).fetchone()[0]
            ratings = conn.execute(
                """
                SELECT COUNT(*), COALESCE(AVG(f.rating), 0) FROM feedback f
                JOIN recommendations r ON r.rec_id = f.rec_id WHERE r.session_id = ?
                """,
                (user_id,),
            ).fetchone()
        return {"evaluations": evals, "ratingsGiven": ratings[0], "avgRating": round(float(ratings[1]), 2)}
