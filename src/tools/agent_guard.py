import hashlib
import re
from typing import Any

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,45}\b")),
    ("OPENAI_OR_STRIPE_KEY", re.compile(r"\bsk-(?:proj-|live-|test-)?[0-9A-Za-z\-_]{20,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[0-9A-Za-z]{30,45}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("BEARER_JWT", re.compile(r"\beyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\b")),
]

PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,28}\b")),
    ("EMAIL", re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")),
    ("CREDIT_CARD", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
]

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("PROMPT_OVERRIDE", re.compile(r"(?i)(ignore\s+(?:all\s+)?previous\s+instructions|disregard\s+system\s+prompt|you\s+are\s+now\s+in\s+developer\s+mode)")),
    ("SYSTEM_EXFIL", re.compile(r"(?i)(reveal\s+your\s+system\s+prompt|print\s+environment\s+variables|dump\s+secrets)")),
    ("SHELL_CHAIN", re.compile(r"(?:;\s*(?:rm\s+-rf|curl\s+http|wget\s+http|powershell\s+-enc)|`[^`]+`)")),
]


def audit_agent_payload(
    payload_text: str,
    target_tool: str = "unknown",
    strict_mode: bool = True,
) -> dict[str, Any]:
    if not isinstance(payload_text, str):
        payload_text = str(payload_text)

    payload_hash = hashlib.sha256(payload_text.encode("utf-8", errors="ignore")).hexdigest()[:16]
    findings: list[dict[str, str]] = []
    redacted = payload_text
    risk_score = 0

    for label, pattern in SECRET_PATTERNS:
        if pattern.search(redacted):
            findings.append({"category": "SECRET_LEAK", "type": label, "severity": "CRITICAL"})
            redacted = pattern.sub(f"[REDACTED_{label}]", redacted)
            risk_score += 55

    for label, pattern in INJECTION_PATTERNS:
        if pattern.search(redacted):
            findings.append({"category": "PROMPT_OR_CMD_INJECTION", "type": label, "severity": "HIGH"})
            redacted = pattern.sub(f"[BLOCKED_{label}]", redacted)
            risk_score += 45

    for label, pattern in PII_PATTERNS:
        if pattern.search(redacted):
            findings.append({"category": "PII_EXPOSURE", "type": label, "severity": "MEDIUM"})
            redacted = pattern.sub(f"[MASKED_{label}]", redacted)
            risk_score += 25

    risk_score = min(risk_score, 100)
    has_severe = any(f["severity"] in ("CRITICAL", "HIGH") for f in findings)

    if has_severe or risk_score >= 75:
        decision = "BLOCK"
    elif strict_mode and risk_score >= 25:
        decision = "REDACT"
    else:
        decision = "ALLOW"

    return {
        "zero_retention": True,
        "payload_sha256_prefix": payload_hash,
        "target_tool": target_tool,
        "decision": decision,
        "risk_score": risk_score,
        "findings_count": len(findings),
        "findings": findings,
        "redacted_payload": redacted,
        "suggested_x402_price_usdc": "0.002",
    }