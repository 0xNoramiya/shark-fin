"""Tests for the advisory LLM enrichment layer.

No network. A fake client stands in for the API everywhere, which is only
possible because every entry point takes an injectable ``llm``.

The tests that matter most are the ones asserting what the model is *not*
shown. The layer's whole claim is that it never sees raw collected content, and
a claim like that is worth exactly as much as the test holding it in place.
"""

from __future__ import annotations

import json

import pytest

from app.config import settings
from app.enrichment.adjudicator import adjudicate, adjudicate_text
from app.enrichment.brief import write_brief
from app.enrichment.client import LLMClient, _HourlyBudget
from app.enrichment.guard import QueryRejected, filter_queries, validate_query
from app.enrichment.queries import generate_queries
from app.enrichment.shapes import profile_candidates


class FakeLLM(LLMClient):
    """Records what it was asked, returns what it was told to."""

    def __init__(self, response: str | dict | None = None) -> None:
        super().__init__(api_key="test-key")
        self._response = response
        self.prompts: list[str] = []
        self.systems: list[str] = []

    async def complete(self, *, system, prompt, max_tokens=512, fast=False):
        self.systems.append(system)
        self.prompts.append(prompt)
        if self._response is None:
            return None
        if isinstance(self._response, dict):
            return json.dumps(self._response)
        return self._response

    async def complete_json(self, *, system, prompt, max_tokens=512, fast=False):
        self.systems.append(system)
        self.prompts.append(prompt)
        return self._response if isinstance(self._response, dict) else None


# ── guard ───────────────────────────────────────────────────────────────────


def test_valid_dork_passes():
    q = validate_query('"data nasabah" "bocor" filetype:csv')
    assert q == '"data nasabah" "bocor" filetype:csv'


def test_whitespace_is_normalised():
    assert validate_query('  "NIK"    "NPWP"  ') == '"NIK" "NPWP"'


@pytest.mark.parametrize(
    "query,fragment",
    [
        ("", "empty"),
        ("   ", "empty"),
        ('"nasabah" cache:example.com', "disallowed operator"),
        ('"nasabah" allinurl:x', "disallowed operator"),
        ('"nasabah" filetype:txt' + " x" * 200, "too long"),
        ('"nasabah filetype:txt', "unbalanced quotes"),
        ("nasabah filetype:txt\x00", "control characters"),
        ("resep rendang terenak filetype:txt", "cue term"),
        ('"nasabah" inurl:login', "authentication surface"),
        ('"nasabah" inurl:wp-admin', "authentication surface"),
        (
            '"nasabah" site:a.com filetype:txt intitle:x inurl:y intext:z',
            "too many operators",
        ),
    ],
)
def test_rejected_queries(query, fragment):
    with pytest.raises(QueryRejected) as exc:
        validate_query(query)
    assert fragment in str(exc.value)


def test_admin_surface_rejected_even_with_valid_cue():
    """The solution boundary is not negotiable by adding a mission word."""
    with pytest.raises(QueryRejected):
        validate_query('"data nasabah" inurl:admin')


def test_filter_queries_splits_and_deduplicates():
    accepted, rejected = filter_queries(
        [
            '"data nasabah" filetype:csv',
            '"DATA NASABAH" FILETYPE:CSV',  # same query, different case
            "resep rendang",
            '"combolist" "BRI"',
        ]
    )
    assert accepted == ['"data nasabah" filetype:csv', '"combolist" "BRI"']
    assert len(rejected) == 1
    assert "cue term" in rejected[0][1]


# ── shapes: the privacy boundary ────────────────────────────────────────────

COMBOLIST = "\n".join(
    [
        "FRESH COMBOLIST INTERNET BANKING BRI",
        "rudi_hartono:Rahasia123",
        "siti_aminah:Bunga2019",
        "budi.santoso:P4ssw0rd!",
        "agus_wijaya:Jakarta45",
        "dewi_lestari:Mawar888",
        "eko_prasetyo:Garuda007",
    ]
)


def test_prose_is_not_a_candidate():
    text = "Rapat: pukul 10.00. Agenda: laporan kuartal. Lokasi: ruang A."
    assert profile_candidates(text) is None


def test_short_block_is_not_a_candidate():
    """Below the floor, adjudicating would burn calls on config files."""
    assert profile_candidates("a:b\nc:d\ne:f") is None


def test_combolist_is_profiled():
    report = profile_candidates(COMBOLIST)
    assert report is not None
    assert report.candidate_lines == 6
    assert report.shapes
    assert "combolist" in report.context_cues
    assert "bri" in report.context_cues


def test_profile_never_carries_the_values():
    """The single most important test in this file.

    Every username and password from the block must be absent from the payload
    that gets serialised into a prompt.
    """
    report = profile_candidates(COMBOLIST)
    assert report is not None
    payload = json.dumps(report.as_prompt_payload(), ensure_ascii=False).lower()

    for secret in [
        "rudi_hartono", "rahasia123", "siti_aminah", "bunga2019",
        "budi.santoso", "p4ssw0rd", "agus_wijaya", "jakarta45",
        "dewi_lestari", "mawar888", "eko_prasetyo", "garuda007",
    ]:
        assert secret not in payload, f"{secret!r} leaked into the prompt payload"


def test_email_anchored_lines_are_excluded():
    """Those already have a deterministic anchor and need no adjudication."""
    text = "\n".join(
        [
            "combolist bank",
            "a@bank.co.id:Secret123",
            "b@bank.co.id:Secret456",
            "c@bank.co.id:Secret789",
            "d@bank.co.id:Secret012",
            "e@bank.co.id:Secret345",
        ]
    )
    assert profile_candidates(text) is None


# ── client ──────────────────────────────────────────────────────────────────


async def test_client_disabled_without_key():
    llm = LLMClient(api_key="")
    assert llm.enabled is False
    assert await llm.complete(system="s", prompt="p") is None


def test_hourly_budget_caps_calls():
    budget = _HourlyBudget(limit=3)
    assert [budget.try_spend() for _ in range(5)] == [True, True, True, False, False]


async def test_budget_exhaustion_returns_none_not_error():
    llm = LLMClient(api_key="k", max_calls_per_hour=0)
    assert await llm.complete(system="s", prompt="p") is None


# ── adjudicator ─────────────────────────────────────────────────────────────


async def test_adjudication_above_threshold_is_returned():
    llm = FakeLLM({
        "is_credential_dump": True,
        "confidence": 0.92,
        "reasoning_id": "300 baris dengan bentuk seragam",
    })
    verdict = await adjudicate_text(COMBOLIST, llm=llm)
    assert verdict is not None
    assert verdict.confidence == 0.92
    assert verdict.model_assisted is True
    assert "seragam" in verdict.reason


async def test_low_confidence_is_discarded():
    llm = FakeLLM({"is_credential_dump": True, "confidence": 0.3})
    assert await adjudicate_text(COMBOLIST, llm=llm) is None


async def test_negative_verdict_is_discarded():
    llm = FakeLLM({"is_credential_dump": False, "confidence": 0.99})
    assert await adjudicate_text(COMBOLIST, llm=llm) is None


async def test_malformed_verdict_is_survivable():
    llm = FakeLLM({"nonsense": True})
    assert await adjudicate_text(COMBOLIST, llm=llm) is None


async def test_out_of_range_confidence_rejected():
    llm = FakeLLM({"is_credential_dump": True, "confidence": 7.0})
    assert await adjudicate_text(COMBOLIST, llm=llm) is None


async def test_prose_never_reaches_the_model():
    """Profiling is deterministic and runs first, so ordinary text costs zero."""
    llm = FakeLLM({"is_credential_dump": True, "confidence": 0.99})
    assert await adjudicate_text("Rapat pukul 10.00 di ruang A.", llm=llm) is None
    assert llm.prompts == []


async def test_disabled_layer_returns_none():
    llm = LLMClient(api_key="")
    report = profile_candidates(COMBOLIST)
    assert await adjudicate(report, llm=llm) is None


# ── brief ───────────────────────────────────────────────────────────────────


async def test_brief_is_returned_and_versioned():
    llm = FakeLLM("Kemungkinan iklan penjualan. Periksa umur postingnya dulu.")
    brief = await write_brief(
        "preview aman",
        entity_counts={"CREDIT_CARD": 3},
        risk_score=88,
        factors=["volume_high (12450 records)"],
        llm=llm,
    )
    assert brief is not None
    assert brief.text.startswith("Kemungkinan")
    assert brief.prompt_version


async def test_brief_output_is_redacted():
    """Even a model shown only redacted text has its output redacted again."""
    llm = FakeLLM("Ditemukan kartu 4111 1111 1111 1111 pada temuan ini.")
    brief = await write_brief(
        "preview",
        entity_counts={},
        risk_score=10,
        factors=[],
        llm=llm,
    )
    assert brief is not None
    assert "4111111111111111" not in brief.text.replace(" ", "")


async def test_brief_prompt_carries_no_raw_content():
    llm = FakeLLM("ringkasan")
    await write_brief(
        "user=admin pass=Mandiri_Secure1",
        entity_counts={"CREDENTIAL": 1},
        risk_score=70,
        factors=[],
        llm=llm,
    )
    assert "Mandiri_Secure1" not in llm.prompts[0]


async def test_brief_disabled_without_key():
    assert (
        await write_brief(
            "p", entity_counts={}, risk_score=1, factors=[], llm=LLMClient(api_key="")
        )
        is None
    )


# ── query generation ────────────────────────────────────────────────────────


async def test_generated_queries_are_guarded():
    llm = FakeLLM({
        "queries": [
            '"data nasabah" "bocor" site:pastebin.com',   # valid
            '"nasabah" inurl:login',                       # out of scope
            "cheap flights to bali",                       # off-mission
            '"NIK" "NPWP" cache:example.com',              # bad operator
        ]
    })
    out = await generate_queries([], llm=llm)
    assert out == ['"data nasabah" "bocor" site:pastebin.com']


async def test_generated_duplicates_of_existing_are_dropped():
    existing = ['"data nasabah" "bocor" filetype:csv']
    llm = FakeLLM({"queries": ['"DATA NASABAH" "BOCOR" FILETYPE:CSV']})
    assert await generate_queries(existing, llm=llm) == []


async def test_generation_failure_falls_back_to_empty():
    """A failed round degrades to the static list, it never shrinks it."""
    assert await generate_queries(["x"], llm=FakeLLM(None)) == []


async def test_generation_disabled_without_key():
    assert await generate_queries([], llm=LLMClient(api_key="")) == []


# ── configuration defaults ──────────────────────────────────────────────────


def test_layer_is_off_by_default_in_tests():
    """The suite must exercise the deterministic path, not a live API."""
    assert settings.ANTHROPIC_API_KEY == ""
