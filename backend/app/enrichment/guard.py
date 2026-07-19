"""Deterministic validation of model-generated search queries.

A generated query is untrusted input that this system then *executes* against a
third-party API. Everything the model produces therefore passes through a rule
that a human can read and check, and anything failing it is dropped rather than
repaired: a query the guard cannot parse is a query nobody can vouch for.

The guard also keeps generation inside the product's stated boundary. SHARK-Fin
looks for leaked data, not for attackable infrastructure, so operators that
hunt login and admin surfaces are rejected even though a search API would
happily answer them.
"""

from __future__ import annotations

import re

# Operators the product has a legitimate use for. Anything else is refused
# rather than stripped, so a rejected query is visible instead of silently
# becoming a different query than the model proposed.
ALLOWED_OPERATORS = {"site", "filetype", "extension", "intitle", "inurl", "intext"}

MAX_QUERY_LENGTH = 200
MAX_OPERATORS = 4

# Reconnaissance of authentication surfaces is outside the solution boundary
# documented in the proposal. These are refused regardless of how they are
# phrased in the operator value.
FORBIDDEN_INURL = re.compile(
    r"(?i)\b(login|signin|admin|wp-admin|phpmyadmin|dashboard|portal|cpanel)\b"
)

# At least one of these must appear, otherwise the query has drifted off-mission
# into generic scraping. Kept broad enough for Indonesian slang the collectors
# actually encounter.
MISSION_CUES = re.compile(
    r"(?i)\b("
    r"nik|npwp|nasabah|rekening|kartu\s*kredit|cvv|combo\s*list|combolist|"
    r"fullz|dump|bocor|kebocoran|leak|breach|bank|banking|bri|bca|bni|mandiri|"
    r"btn|cimb|permata|danamon|ovo|gopay|dana|shopeepay|internet\s*banking|"
    r"mobile\s*banking|kredensial|credential|password|sandi|otp|ktp"
    r")\b"
)

_OPERATOR_RE = re.compile(r"(?i)\b([a-z]+):")
# Control characters would corrupt the outbound request; the search APIs are
# called with the query as a URL parameter.
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


class QueryRejected(ValueError):
    """Raised with a human-readable reason so rejections can be logged."""


def validate_query(query: str) -> str:
    """Return the normalised query, or raise :class:`QueryRejected`."""
    if not query or not query.strip():
        raise QueryRejected("empty query")

    q = " ".join(query.strip().split())

    if _CONTROL_RE.search(q):
        raise QueryRejected("control characters in query")

    if len(q) > MAX_QUERY_LENGTH:
        raise QueryRejected(f"query too long ({len(q)} > {MAX_QUERY_LENGTH})")

    if q.count('"') % 2:
        raise QueryRejected("unbalanced quotes")

    operators = [m.group(1).lower() for m in _OPERATOR_RE.finditer(q)]
    unknown = sorted(set(operators) - ALLOWED_OPERATORS)
    if unknown:
        raise QueryRejected(f"disallowed operator(s): {', '.join(unknown)}")

    if len(operators) > MAX_OPERATORS:
        raise QueryRejected(f"too many operators ({len(operators)} > {MAX_OPERATORS})")

    if FORBIDDEN_INURL.search(q):
        raise QueryRejected("targets an authentication surface (out of scope)")

    if not MISSION_CUES.search(q):
        raise QueryRejected("no Indonesian financial-leak cue term")

    return q


def filter_queries(queries: list[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """Split *queries* into accepted and ``(query, reason)`` rejected pairs.

    Duplicates are collapsed case-insensitively so a model that restates the
    same query in two ways does not double the API spend.
    """
    accepted: list[str] = []
    rejected: list[tuple[str, str]] = []
    seen: set[str] = set()

    for raw in queries:
        try:
            q = validate_query(raw)
        except QueryRejected as exc:
            rejected.append((raw, str(exc)))
            continue
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        accepted.append(q)

    return accepted, rejected
