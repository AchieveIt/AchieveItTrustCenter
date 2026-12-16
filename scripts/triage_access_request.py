#!/usr/bin/env python3
"""Decide whether a Trust Center access-request issue comes from an allowed email domain.

Used by .github/workflows/triage-access-requests.yml. Reads the issue body from
ISSUE_BODY and writes is_access_request, email, domain and allowed to
GITHUB_OUTPUT (or stdout when GITHUB_OUTPUT is unset).
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass

# Exact domains (and their subdomains) that may request access. TLD suffixes
# below admit any agency or military domain.
DEFAULT_ALLOWED_DOMAINS = ("achieveit.com", "sunstonesecure.com")
ALLOWED_TLDS = (".gov", ".mil")

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)
EMAIL_FIELD_RE = re.compile(
    r"(?is)^###\s+Requester email\s*(.*?)(?:^###\s+|\Z)", re.MULTILINE
)


@dataclass(frozen=True)
class Triage:
    is_access_request: bool
    email: str
    domain: str
    allowed: bool


def parse_allowed_domains(value: str | None) -> tuple[str, ...]:
    if not value:
        return DEFAULT_ALLOWED_DOMAINS
    return tuple(d.strip().lower().lstrip(".") for d in value.split(",") if d.strip())


def is_allowed_domain(domain: str, allowed_domains=DEFAULT_ALLOWED_DOMAINS) -> bool:
    domain = domain.lower().rstrip(".")
    if not domain:
        return False
    if any(domain == d or domain.endswith("." + d) for d in allowed_domains):
        return True
    return domain.endswith(ALLOWED_TLDS)


def triage(body: str | None, allowed_domains=DEFAULT_ALLOWED_DOMAINS) -> Triage:
    body = body or ""
    is_access_request = "### Requester email" in body and "### Access need" in body

    field = EMAIL_FIELD_RE.search(body)
    field_text = field.group(1) if field else body

    match = EMAIL_RE.search(field_text)
    email = match.group(0).lower() if match else ""
    domain = email.rsplit("@", 1)[1].rstrip(".") if "@" in email else ""

    return Triage(
        is_access_request=is_access_request,
        email=email,
        domain=domain,
        allowed=is_allowed_domain(domain, allowed_domains),
    )


def format_outputs(result: Triage) -> str:
    def flag(value: bool) -> str:
        return "true" if value else "false"

    return (
        f"is_access_request={flag(result.is_access_request)}\n"
        f"email={result.email}\n"
        f"domain={result.domain}\n"
        f"allowed={flag(result.allowed)}\n"
    )


def main() -> int:
    result = triage(
        os.environ.get("ISSUE_BODY"),
        parse_allowed_domains(os.environ.get("ALLOWED_DOMAINS")),
    )
    text = format_outputs(result)
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
