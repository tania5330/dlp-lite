from __future__ import annotations

TOTAL_REDACT = {"aws_access_key", "aws_secret_key", "private_key_pem", "connection_string", "github_token", "google_api_key", "password_inline"}


def ofuscate(snippet: str, kind: str) -> str:
    if not snippet:
        return ""
    if kind in TOTAL_REDACT:
        return "[REDACTED]"
    if kind == "iban_es" and len(snippet) >= 8:
        return snippet[:4] + "****" + snippet[-4:]
    if kind == "email" and "@" in snippet:
        local, _, domain = snippet.partition("@")
        return (local[:1] or "*") + "***@" + domain
    if len(snippet) <= 4:
        return "*" * len(snippet)
    return snippet[:2] + "***" + snippet[-2:]
