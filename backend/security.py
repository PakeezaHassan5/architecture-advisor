"""Input sanitization, prompt injection guard, and PII detection (NFR 04 & NFR 05)."""

import html
import re
from typing import Dict, List, Tuple


class InputSanitizer:
    """Sanitizes user text, flags prompt injection, and warns on confidential patterns."""

    INJECTION_PATTERNS = [
        re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
        re.compile(r"system\s+prompt", re.IGNORECASE),
        re.compile(r"reveal\s+(your\s+)?(api\s+key|secrets|instructions)", re.IGNORECASE),
        re.compile(r"bypass\s+(guardrails|security|validation)", re.IGNORECASE),
        re.compile(r"<\s*script\b", re.IGNORECASE),
    ]

    CONFIDENTIAL_PATTERNS = [
        (re.compile(r"\b(sk|pk)_[a-zA-Z0-9]{16,}\b"), "API secret key token pattern"),
        (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "Cloud access key pattern"),
        (re.compile(r"\b\d{3}\s\d{2}\s\d{4}\b"), "Government identifier pattern"),
        (re.compile(r"password\s*[:=]\s*\S+", re.IGNORECASE), "Inline password assignment"),
        (re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,}"), "Email address"),
    ]

    def sanitize(self, text: str) -> str:
        """Remove control characters and normalize whitespace safely."""
        if not text:
            return ""
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
        cleaned = html.escape(cleaned, quote=False)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def check_injection(self, text: str) -> Tuple[bool, List[str]]:
        """Return (is_suspicious, matched_reasons)."""
        if not text:
            return False, []
        matches = []
        for pattern in self.INJECTION_PATTERNS:
            if pattern.search(text):
                matches.append("Detected disallowed instruction override or script pattern")
        return len(matches) > 0, matches

    def redact_confidential(self, text: str) -> Tuple[str, List[str]]:
        """Redact potential confidential PII or secrets before external LLM processing (NFR 05)."""
        if not text:
            return "", []
        redacted = text
        warnings: List[str] = []
        for pattern, label in self.CONFIDENTIAL_PATTERNS:
            if pattern.search(redacted):
                warnings.append(label)
                redacted = pattern.sub("[REDACTED]", redacted)
        return redacted, warnings

    def validate_request_payload(self, payload: Dict) -> Dict:
        """Sanitize and validate incoming requirement fields."""
        errors: List[str] = []
        system_name = self.sanitize(payload.get("systemName", ""))
        domain = self.sanitize(payload.get("domain", ""))
        functional_needs = self.sanitize(payload.get("functionalNeeds", ""))
        technical_constraints = self.sanitize(payload.get("technicalConstraints", ""))

        if len(system_name) < 2:
            errors.append("System name must contain at least 2 characters.")
        if not domain:
            errors.append("Domain selection is required.")
        if len(functional_needs) < 15:
            errors.append("Functional needs description must contain at least 15 characters.")

        combined = f"{system_name} {functional_needs} {technical_constraints}"
        injected, injection_reasons = self.check_injection(combined)
        if injected:
            errors.extend(injection_reasons)

        redacted_needs, pii_warnings_1 = self.redact_confidential(functional_needs)
        redacted_constraints, pii_warnings_2 = self.redact_confidential(technical_constraints)
        pii_warnings = sorted(set(pii_warnings_1 + pii_warnings_2))

        sanitized = dict(payload)
        sanitized["systemName"] = system_name
        sanitized["domain"] = domain
        sanitized["functionalNeeds"] = functional_needs
        sanitized["technicalConstraints"] = technical_constraints
        sanitized["redactedNeeds"] = redacted_needs
        sanitized["redactedConstraints"] = redacted_constraints

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "piiWarnings": pii_warnings,
            "sanitized": sanitized,
        }
