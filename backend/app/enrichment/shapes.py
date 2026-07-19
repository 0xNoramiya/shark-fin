"""Structural profiles of credential-dump candidates.

The classifier anchors on things it can verify: an email, a phone number, a card
number that passes Luhn. A combolist of bare usernames (``rudi_h:pass123``) has
no such anchor, which is why the proposal lists it as a known gap. Regex cannot
separate it from ordinary prose containing a colon.

A model can make that judgement. It must not, however, be shown the data — that
would hand leaked credentials to a third-party API and undo the entire storage
model, which goes to some length never to persist the raw text at all.

So nothing here returns text. A candidate block is reduced to its *shape*: how
long the tokens are, which character classes they draw from, how many
consecutive lines repeat the pattern, and which generic banking words appear
nearby. The model judges the shape. The values never leave the process.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, asdict
from typing import Any

# A pair of non-space tokens joined by one of the separators a dump uses. This
# is intentionally loose — precision is the adjudicator's job, not this one's.
_CANDIDATE_LINE = re.compile(
    r"(?m)^[ \t]*([^\s:;|]{3,64})\s*[:;|]\s*([^\s:;|]{3,64})[ \t]*$"
)

_EMAIL = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE = re.compile(r"^(?:\+62|62|0)8\d{7,11}$")

# Generic vocabulary only. These are ordinary words, not identifiers, so
# reporting which ones occur discloses nothing about any individual.
_CONTEXT_CUES = re.compile(
    r"(?i)\b("
    r"combo|combolist|fullz|dump|leak|bocor|kebocoran|nasabah|rekening|"
    r"internet\s*banking|mobile\s*banking|login|akun|account|password|sandi|"
    r"bri|bca|bni|mandiri|btn|cimb|permata|danamon|ovo|gopay|dana|shopeepay|"
    r"fresh|valid|hq|private|sell|jual|harga|price"
    r")\b"
)

# Below this a colon-separated pair is far more likely to be prose, a config
# line or a timestamp than a dump. Adjudicating those wastes calls.
MIN_CANDIDATE_LINES = 5
MAX_SHAPES_REPORTED = 5


def _charset(token: str) -> str:
    """Name the character class of *token* without revealing it."""
    if _EMAIL.match(token):
        return "email"
    if _PHONE.match(token):
        return "id_phone"
    if token.isdigit():
        return "digits"
    if re.fullmatch(r"[A-Za-z]+", token):
        return "alpha"
    if re.fullmatch(r"[A-Za-z0-9]+", token):
        return "alnum"
    if re.fullmatch(r"[A-Za-z0-9._-]+", token):
        return "alnum_punct"
    return "mixed_symbols"


def _classes(token: str) -> list[str]:
    out = []
    if any(c.islower() for c in token):
        out.append("lower")
    if any(c.isupper() for c in token):
        out.append("upper")
    if any(c.isdigit() for c in token):
        out.append("digit")
    if any(not c.isalnum() for c in token):
        out.append("symbol")
    return out


@dataclass(frozen=True)
class LineShape:
    """One candidate line, described without any of its content."""

    separator: str
    left_charset: str
    left_length: int
    right_charset: str
    right_length: int
    right_classes: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["right_classes"] = list(self.right_classes)
        return d


@dataclass
class ShapeReport:
    """What the adjudicator is allowed to see."""

    candidate_lines: int
    total_lines: int
    shapes: list[tuple[LineShape, int]] = field(default_factory=list)
    context_cues: list[str] = field(default_factory=list)
    left_charset_mix: dict[str, int] = field(default_factory=dict)

    def as_prompt_payload(self) -> dict[str, Any]:
        return {
            "candidate_lines": self.candidate_lines,
            "total_lines": self.total_lines,
            "dominant_shapes": [
                {"shape": s.as_dict(), "occurrences": n} for s, n in self.shapes
            ],
            "left_token_charsets": self.left_charset_mix,
            "context_words_present": self.context_cues,
        }


def profile_candidates(text: str) -> ShapeReport | None:
    """Describe the dump-like structure of *text*, or ``None`` if there is none.

    Lines whose left token is already an email or a phone number are excluded:
    the deterministic scanner anchors on those, so they need no adjudication.
    """
    lines = text.splitlines()
    matches = _CANDIDATE_LINE.findall(text)
    if not matches:
        return None

    shapes: Counter[LineShape] = Counter()
    left_mix: Counter[str] = Counter()

    for left, right in matches:
        left_cs = _charset(left)
        if left_cs in ("email", "id_phone"):
            continue  # already covered deterministically
        left_mix[left_cs] += 1
        shapes[
            LineShape(
                separator=":",
                left_charset=left_cs,
                left_length=len(left),
                right_charset=_charset(right),
                right_length=len(right),
                right_classes=tuple(_classes(right)),
            )
        ] += 1

    candidate_lines = sum(shapes.values())
    if candidate_lines < MIN_CANDIDATE_LINES:
        return None

    cues = sorted({m.group(1).lower() for m in _CONTEXT_CUES.finditer(text)})

    return ShapeReport(
        candidate_lines=candidate_lines,
        total_lines=len(lines),
        shapes=shapes.most_common(MAX_SHAPES_REPORTED),
        context_cues=cues,
        left_charset_mix=dict(left_mix),
    )
