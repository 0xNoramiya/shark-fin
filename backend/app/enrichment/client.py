"""Thin Anthropic Messages API client for the enrichment layer.

Three properties matter more than features here:

* **Optional.** No API key means the layer is off, the same way a collector with
  no credentials logs once and returns. Nothing downstream may assume it ran.
* **Silent on failure.** Enrichment is advisory. A timeout, a rate limit or a
  malformed response must never break the classification pipeline, so every
  entry point returns ``None`` instead of raising.
* **Budgeted.** A collector loop that misbehaves would otherwise turn into an
  unbounded bill. Calls are capped per rolling hour, in-process.

Deliberately built on ``httpx`` (already a dependency) rather than the SDK: it
keeps the container image unchanged and makes the whole thing trivial to fake
in tests.
"""

from __future__ import annotations

import json
import logging
import time
from collections import deque
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"

# Bumped whenever a prompt changes meaning. Persisted alongside every result so
# an output can always be traced back to the instructions that produced it —
# the same reason the audit trail records who changed a status.
PROMPT_VERSION = "2026-07-20.1"


class _HourlyBudget:
    """Rolling one-hour call counter."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._calls: deque[float] = deque()

    def try_spend(self) -> bool:
        now = time.monotonic()
        cutoff = now - 3600
        while self._calls and self._calls[0] < cutoff:
            self._calls.popleft()
        if len(self._calls) >= self._limit:
            return False
        self._calls.append(now)
        return True

    @property
    def spent(self) -> int:
        return len(self._calls)


class LLMClient:
    """Minimal async wrapper around the Messages API."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        model: str | None = None,
        fast_model: str | None = None,
        timeout: float | None = None,
        max_calls_per_hour: int | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.ANTHROPIC_API_KEY
        self._model = model or settings.LLM_MODEL
        self._fast_model = fast_model or settings.LLM_FAST_MODEL
        self._timeout = timeout if timeout is not None else settings.LLM_TIMEOUT
        self._budget = _HourlyBudget(
            max_calls_per_hour
            if max_calls_per_hour is not None
            else settings.LLM_MAX_CALLS_PER_HOUR
        )
        self._warned = False

    @property
    def enabled(self) -> bool:
        return bool(self._api_key)

    def _warn_once(self) -> None:
        if not self._warned:
            logger.warning(
                "ANTHROPIC_API_KEY not set — LLM enrichment disabled. "
                "Detection and scoring are unaffected."
            )
            self._warned = True

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        max_tokens: int = 512,
        fast: bool = False,
    ) -> str | None:
        """Return the model's text, or ``None`` if unavailable for any reason."""
        if not self.enabled:
            self._warn_once()
            return None

        if not self._budget.try_spend():
            logger.warning(
                "LLM hourly budget exhausted (%d calls) — skipping enrichment",
                self._budget.spent,
            )
            return None

        model = self._fast_model if fast else self._model
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    API_URL,
                    headers={
                        "x-api-key": self._api_key,
                        "anthropic-version": API_VERSION,
                        "content-type": "application/json",
                    },
                    json=payload,
                )
        except httpx.HTTPError as exc:
            logger.warning("LLM request failed: %s", exc)
            return None

        if resp.status_code != 200:
            logger.warning("LLM returned %d: %s", resp.status_code, resp.text[:200])
            return None

        try:
            blocks = resp.json().get("content", [])
        except ValueError:
            logger.warning("LLM returned non-JSON body")
            return None

        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        return text.strip() or None

    async def complete_json(
        self,
        *,
        system: str,
        prompt: str,
        max_tokens: int = 512,
        fast: bool = False,
    ) -> dict[str, Any] | None:
        """Same as :meth:`complete`, parsed as a JSON object.

        Models occasionally wrap JSON in prose or a fenced block even when asked
        not to, so the outermost braces are extracted rather than trusting the
        response to be bare JSON.
        """
        raw = await self.complete(
            system=system, prompt=prompt, max_tokens=max_tokens, fast=fast
        )
        if not raw:
            return None

        start, end = raw.find("{"), raw.rfind("}")
        if start == -1 or end <= start:
            logger.warning("LLM response contained no JSON object")
            return None

        try:
            parsed = json.loads(raw[start : end + 1])
        except ValueError:
            logger.warning("LLM response was not parseable JSON")
            return None

        return parsed if isinstance(parsed, dict) else None


client = LLMClient()
