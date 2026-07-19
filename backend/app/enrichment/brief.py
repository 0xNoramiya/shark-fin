"""A short analyst brief in Bahasa Indonesia, written from redacted input only.

The dashboard already shows what was detected and why the score is what it is.
What it does not say is what the finding probably *is* — an advertisement, a
sample teaser, a full dump, a researcher's disclosure — and that judgement is
the first thing an analyst makes on opening a row. It is also exactly the kind
of judgement that is easy for a model and awkward for a rule.

Two constraints hold this in place:

* The model receives the **redacted preview**, and :func:`redact` is applied
  again here rather than trusting the caller. Redaction is idempotent, so the
  second pass costs nothing and removes a whole class of future mistake, where
  some new call site passes raw text without noticing.
* The brief is decoration on top of a decision already made. It is generated
  after scoring and it is stored beside the score, never inside it.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.classifier.patterns import redact
from app.config import settings
from app.enrichment.client import PROMPT_VERSION, LLMClient, client as default_client

SYSTEM = """Anda asisten analis untuk platform intelijen ancaman keuangan Indonesia.

Anda menerima pratinjau temuan yang SUDAH diredaksi, daftar tipe entitas yang \
terdeteksi, skor risiko, dan faktor pembentuk skornya. Nilai aslinya sudah \
dihapus dan tidak akan pernah Anda lihat.

Tulis ringkasan 2 sampai 3 kalimat untuk analis yang baru membuka temuan ini. \
Jawab tiga hal: kemungkinan besar ini apa (iklan penjualan, sampel, dump utuh, \
pengungkapan peneliti, atau salah deteksi), apa yang perlu diperiksa lebih \
dulu, dan seberapa mendesak.

Aturan:
- Bahasa Indonesia, lugas, tanpa basa-basi pembuka.
- Jangan mengarang detail yang tidak ada di masukan.
- Jangan menyebutkan atau menebak nilai yang diredaksi.
- Jangan menyatakan skor risiko salah; skor dihitung terpisah secara \
deterministik dan bukan wewenang Anda.
- Kalau masukannya terlalu tipis untuk disimpulkan, katakan begitu.

Jawab dengan teks biasa, tanpa JSON dan tanpa judul."""

MAX_PREVIEW_CHARS = 1200


@dataclass
class Brief:
    text: str
    prompt_version: str = PROMPT_VERSION

    def as_dict(self) -> dict[str, object]:
        return {
            "text": self.text,
            "model_assisted": True,
            "prompt_version": self.prompt_version,
        }


def _prompt(
    preview: str,
    entity_counts: dict[str, int],
    risk_score: int,
    factors: list[str],
    source_label: str,
) -> str:
    counts = ", ".join(f"{k}: {v}" for k, v in sorted(entity_counts.items())) or "-"
    factor_lines = "\n".join(f"- {f}" for f in factors) or "- (tidak ada)"
    return (
        f"Sumber: {source_label}\n"
        f"Skor risiko: {risk_score}/100\n"
        f"Entitas terdeteksi: {counts}\n"
        f"Faktor skor:\n{factor_lines}\n\n"
        f"Pratinjau (sudah diredaksi):\n{preview[:MAX_PREVIEW_CHARS]}"
    )


async def write_brief(
    preview: str,
    *,
    entity_counts: dict[str, int],
    risk_score: int,
    factors: list[str],
    source_label: str = "paste",
    llm: LLMClient | None = None,
) -> Brief | None:
    """Return an advisory brief, or ``None`` when the layer is off."""
    llm = llm or default_client
    if not settings.LLM_ANALYST_BRIEF or not llm.enabled:
        return None

    # Belt and braces: redaction is idempotent, so re-running it here is free
    # insurance against a caller that hands over unredacted text.
    safe_preview = redact(preview)

    text = await llm.complete(
        system=SYSTEM,
        prompt=_prompt(
            safe_preview, entity_counts, risk_score, factors, source_label
        ),
        max_tokens=384,
    )
    if not text:
        return None

    # The model was only ever shown redacted text, so it has nothing sensitive
    # to repeat — but its output is stored and served to the dashboard, and the
    # cost of being wrong about that is a PII leak on an API response. Redact
    # the output too.
    return Brief(text=redact(text.strip()))
