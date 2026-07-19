"""Advisory LLM layer sitting beside — never inside — the decision path.

Detection and risk scoring stay deterministic: the same content always produces
the same entities and the same score, and every score can be explained by the
factors that built it. That property is the product's central claim to a
regulator, and a probabilistic model in the middle of it would end the claim.

So this package only ever does three things, all of them advisory and all of
them optional:

============================  ==========================================  =============================
Module                        What it adds                                What it is shown
============================  ==========================================  =============================
:mod:`.queries`               New search queries beyond the static list    Existing queries only
:mod:`.adjudicator`           A verdict on dump-like blocks regex cannot   A structural profile, no text
                              anchor (bare-username combolists)
:mod:`.brief`                 A 2-3 sentence analyst brief                 The redacted preview
============================  ==========================================  =============================

Note the right-hand column. No module in this package is ever given raw
collected content. Generated queries are validated by
:mod:`.guard` before execution, adjudication sees shapes rather than values, and
the brief sees text that has already been through ``redact()`` twice.

With ``ANTHROPIC_API_KEY`` unset the whole layer is inert and the system behaves
exactly as it did before, which is also how the test suite runs it.
"""

from app.enrichment.adjudicator import Adjudication, adjudicate, adjudicate_text
from app.enrichment.brief import Brief, write_brief
from app.enrichment.client import LLMClient, client
from app.enrichment.guard import QueryRejected, filter_queries, validate_query
from app.enrichment.queries import generate_queries
from app.enrichment.shapes import LineShape, ShapeReport, profile_candidates

__all__ = [
    "Adjudication",
    "Brief",
    "LLMClient",
    "LineShape",
    "QueryRejected",
    "ShapeReport",
    "adjudicate",
    "adjudicate_text",
    "client",
    "filter_queries",
    "generate_queries",
    "profile_candidates",
    "validate_query",
    "write_brief",
]
