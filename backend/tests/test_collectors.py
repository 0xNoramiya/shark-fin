"""Tests for the collectors, against fixture responses rather than the network.

The collectors had no tests at all, which is how the GitHub one shipped sending
Google search syntax (`filetype:txt`, boolean `OR`) to an API that accepts
neither, and how the paste one shipped treating an HTTP 200 refusal as an empty
result set — both failing silently, forever, while looking operational.
"""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest

import app.collectors.github as github_mod
import app.collectors.google_dork as dork_mod
import app.collectors.pastesite as paste_mod
from app.collectors.github import QUERIES, GitHubCollector
from app.collectors.google_dork import GoogleDorkCollector
from app.collectors.pastesite import PasteSiteCollector
from app.config import settings


def _mock_client(handler, module):
    """Patch a collector module's httpx.AsyncClient with a MockTransport."""
    class _Client(httpx.AsyncClient):
        def __init__(self, *a, **kw):
            kw["transport"] = httpx.MockTransport(handler)
            super().__init__(*a, **kw)

    return _Client


async def _collect(collector) -> list:
    return [item async for item in collector.collect()]


# ── GitHub ──


class TestGitHubQuerySyntax:
    """GitHub code search is not Google, and rejects Google's operators."""

    def test_no_google_only_filetype_operator(self):
        # `filetype:` is invalid here; the qualifier is `extension:`.
        assert not any("filetype:" in q for q in QUERIES)

    def test_no_site_operator(self):
        assert not any("site:" in q for q in QUERIES)

    def test_no_boolean_or(self):
        # The legacy code-search API has no OR; it would be matched literally.
        assert not any(" OR " in q for q in QUERIES)

    def test_every_query_has_a_search_term(self):
        # A query of bare qualifiers is rejected — there must be a term to match.
        for q in QUERIES:
            terms = [p for p in q.split() if ":" not in p]
            assert terms, f"query has no search term: {q!r}"

    def test_query_delay_respects_the_rate_limit(self):
        # Authenticated code search allows 10 requests/minute.
        assert github_mod.DELAY_BETWEEN_QUERIES >= 60 / 10


class TestGitHubCollector:
    @pytest.mark.asyncio
    async def test_no_token_yields_nothing(self, monkeypatch):
        monkeypatch.setattr(settings, "GITHUB_TOKEN", "")
        assert await _collect(GitHubCollector()) == []

    @pytest.mark.asyncio
    async def test_yields_intel_with_real_commit_date(self, monkeypatch):
        monkeypatch.setattr(settings, "GITHUB_TOKEN", "tok")
        monkeypatch.setattr(github_mod, "QUERIES", ['"npwp" extension:txt'])

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if "search/code" in url:
                return httpx.Response(200, json={"items": [{
                    "repository": {"full_name": "acme/leak", "default_branch": "main"},
                    "path": "dump.txt", "sha": "abc",
                    "html_url": "https://github.com/acme/leak/blob/main/dump.txt",
                }]})
            if "/commits" in url:
                return httpx.Response(200, json=[
                    {"commit": {"committer": {"date": "2026-03-10T08:00:00Z"}}}
                ])
            return httpx.Response(200, text="NPWP: 01.234.567.8-901.234")

        monkeypatch.setattr(github_mod.httpx, "AsyncClient", _mock_client(handler, github_mod))
        items = await _collect(GitHubCollector())

        assert len(items) == 1
        assert items[0].source_type == "GITHUB"
        assert items[0].posted_at == datetime(2026, 3, 10, 8, 0, tzinfo=timezone.utc)
        assert items[0].metadata["repo"] == "acme/leak"

    @pytest.mark.asyncio
    async def test_missing_commit_date_leaves_posted_at_none(self, monkeypatch):
        """Never substitute collection time: it fakes both freshness and MTTD."""
        monkeypatch.setattr(settings, "GITHUB_TOKEN", "tok")
        monkeypatch.setattr(github_mod, "QUERIES", ['"npwp" extension:txt'])

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if "search/code" in url:
                return httpx.Response(200, json={"items": [{
                    "repository": {"full_name": "acme/leak", "default_branch": "main"},
                    "path": "dump.txt", "sha": "abc", "html_url": "https://x/y",
                }]})
            if "/commits" in url:
                return httpx.Response(404)
            return httpx.Response(200, text="NPWP: 01.234.567.8-901.234")

        monkeypatch.setattr(github_mod.httpx, "AsyncClient", _mock_client(handler, github_mod))
        items = await _collect(GitHubCollector())
        assert items[0].posted_at is None

    @pytest.mark.asyncio
    async def test_duplicate_results_are_yielded_once(self, monkeypatch):
        monkeypatch.setattr(settings, "GITHUB_TOKEN", "tok")
        monkeypatch.setattr(github_mod, "QUERIES", ['a', 'b'])

        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if "search/code" in url:
                return httpx.Response(200, json={"items": [{
                    "repository": {"full_name": "acme/leak", "default_branch": "main"},
                    "path": "dump.txt", "sha": "same-sha", "html_url": "https://x/y",
                }]})
            if "/commits" in url:
                return httpx.Response(200, json=[])
            return httpx.Response(200, text="NPWP: 01.234.567.8-901.234")

        monkeypatch.setattr(github_mod, "DELAY_BETWEEN_QUERIES", 0)
        monkeypatch.setattr(github_mod.httpx, "AsyncClient", _mock_client(handler, github_mod))
        assert len(await _collect(GitHubCollector())) == 1


# ── Google dork ──


class TestGoogleDorkCollector:
    @pytest.mark.asyncio
    async def test_no_credentials_yields_nothing(self, monkeypatch):
        monkeypatch.setattr(settings, "GOOGLE_CSE_API_KEY", "")
        monkeypatch.setattr(settings, "GOOGLE_CSE_ID", "")
        assert await _collect(GoogleDorkCollector()) == []

    @pytest.mark.asyncio
    async def test_posted_at_is_none_because_cse_has_no_publish_time(
        self, monkeypatch
    ):
        monkeypatch.setattr(settings, "GOOGLE_CSE_API_KEY", "k")
        monkeypatch.setattr(settings, "GOOGLE_CSE_ID", "cx")
        monkeypatch.setattr(dork_mod, "DORKS", ['"data nasabah" "bocor"'])

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"items": [
                {"link": "https://example.com/leak", "title": "Bocoran",
                 "snippet": "data nasabah BRI bocor"}
            ]})

        monkeypatch.setattr(dork_mod.httpx, "AsyncClient", _mock_client(handler, dork_mod))
        items = await _collect(GoogleDorkCollector())
        assert len(items) == 1
        assert items[0].posted_at is None


# ── Paste site ──


class TestPasteSiteCollector:
    @pytest.mark.asyncio
    async def test_pro_refusal_arrives_as_http_200_and_is_not_silent(
        self, monkeypatch, caplog
    ):
        """The scraping API refuses ineligible callers with 200 + a text body.

        raise_for_status() passes, so only the JSON decode fails — which used to
        be swallowed into an empty list, making a permanently dead collector
        look like a quiet one.
        """
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200, text="YOUR IP: 1.2.3.4 DOES NOT HAVE ACCESS. VISIT: ..."
            )

        monkeypatch.setattr(paste_mod.httpx, "AsyncClient", _mock_client(handler, paste_mod))
        with caplog.at_level("ERROR"):
            items = await _collect(PasteSiteCollector())

        assert items == []
        assert any("PRO account" in r.message for r in caplog.records), (
            "a permanently misconfigured collector must say so"
        )

    @pytest.mark.asyncio
    async def test_yields_paste_with_real_publication_time(self, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            if "api_scraping" in str(request.url):
                return httpx.Response(200, json=[
                    {"key": "abc123", "date": "1773000000", "title": "combo",
                     "size": "100", "syntax": "text", "user": "anon"}
                ])
            return httpx.Response(200, text="NIK: 3201011506900001 rekening BCA")

        monkeypatch.setattr(paste_mod, "REQUEST_DELAY", 0)
        monkeypatch.setattr(paste_mod.httpx, "AsyncClient", _mock_client(handler, paste_mod))
        items = await _collect(PasteSiteCollector())

        assert len(items) == 1
        assert items[0].source_type == "PASTE"
        assert items[0].posted_at == datetime.fromtimestamp(1773000000, tz=timezone.utc)

    @pytest.mark.asyncio
    async def test_irrelevant_paste_is_filtered_out(self, monkeypatch):
        def handler(request: httpx.Request) -> httpx.Response:
            if "api_scraping" in str(request.url):
                return httpx.Response(200, json=[{"key": "x", "date": "1773000000"}])
            return httpx.Response(200, text="def hello():\n    return 'world'\n")

        monkeypatch.setattr(paste_mod, "REQUEST_DELAY", 0)
        monkeypatch.setattr(paste_mod.httpx, "AsyncClient", _mock_client(handler, paste_mod))
        assert await _collect(PasteSiteCollector()) == []
