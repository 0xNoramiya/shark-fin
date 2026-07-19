"""Model-generated search queries for the dork and GitHub collectors.

The static dork list covers the phrasings its author happened to think of. The
sellers being monitored do not use those phrasings consistently: they mix
Indonesian and English, abbreviate bank names, and rotate slang faster than a
hand-maintained list can follow. Query generation is a genuinely open-ended
naming problem, which is what a model is good at and a regex is not.

What it is *not* allowed to be is unsupervised. Every generated query passes
:func:`app.enrichment.guard.validate_query` before it can be sent anywhere, and
generation failing simply falls back to the static list. The search results
themselves still go through the same deterministic classifier as everything
else, so a creative query can widen coverage but cannot change what counts as a
finding.
"""

from __future__ import annotations

import logging

from app.config import settings
from app.enrichment.client import LLMClient, client as default_client
from app.enrichment.guard import filter_queries

logger = logging.getLogger(__name__)

SYSTEM = """You generate search-engine queries for an authorised Indonesian \
financial threat-intelligence platform. It monitors PUBLIC sources for leaked \
Indonesian financial data so that banks learn about their own breaches before \
outsiders tell them.

Generate queries that would surface publicly posted leaked data: paste sites, \
public repositories, indexed dumps, forum posts advertising Indonesian banking \
data.

Rules, all mandatory:
- Only these operators: site:, filetype:, extension:, intitle:, inurl:, intext:
- At most 4 operators per query, at most 200 characters
- Every query must contain at least one Indonesian financial term (NIK, NPWP, \
nasabah, rekening, kartu kredit, combolist, a bank name, and so on)
- Never target login, admin, or other authentication surfaces. This platform \
looks for leaked data, not for attackable infrastructure.
- Vary the language: Indonesian, English, and the mixed slang sellers actually \
use. Vary abbreviations of bank names.
- Do not repeat the queries you were given as examples.

Reply with a JSON object only, no prose:
{"queries": ["query one", "query two", ...]}"""


def _prompt(existing: list[str], n: int, source: str) -> str:
    joined = "\n".join(f"- {q}" for q in existing)
    return (
        f"Target search surface: {source}.\n"
        f"Generate {n} NEW queries that do not duplicate these:\n{joined}"
    )


async def generate_queries(
    existing: list[str],
    *,
    count: int = 5,
    source: str = "Google Custom Search",
    llm: LLMClient | None = None,
) -> list[str]:
    """Return validated new queries, or ``[]`` when unavailable.

    Callers append the result to their static list rather than replacing it, so
    a bad generation round degrades coverage back to the baseline instead of
    removing it.
    """
    llm = llm or default_client
    if not settings.LLM_QUERY_GENERATION or not llm.enabled:
        return []

    payload = await llm.complete_json(
        system=SYSTEM,
        prompt=_prompt(existing, count, source),
        max_tokens=1024,
    )
    if not payload:
        return []

    raw = payload.get("queries")
    if not isinstance(raw, list):
        logger.warning("Query generator returned no 'queries' list")
        return []

    candidates = [q for q in raw if isinstance(q, str)]
    accepted, rejected = filter_queries(candidates)

    for query, reason in rejected:
        # Logged rather than silently dropped: a guard that rejects everything
        # is a prompt problem, and it should be visible as one.
        logger.info("Rejected generated query (%s): %s", reason, query[:120])

    existing_lower = {q.lower() for q in existing}
    fresh = [q for q in accepted if q.lower() not in existing_lower]

    logger.info(
        "Query generation: %d proposed, %d accepted, %d new",
        len(candidates), len(accepted), len(fresh),
    )
    return fresh
