"""Production-grade Indonesian financial data regex patterns with validation.

Detects: credit cards (with Luhn), NIK (with date validation), NPWP (with
checksum), bank accounts, credentials, CVV, and bank name mentions.
All patterns are compiled once at module level for performance.
"""

from __future__ import annotations

import enum
import re
from dataclasses import dataclass, field
from typing import List


# ─────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────

class EntityType(str, enum.Enum):
    CREDIT_CARD = "CREDIT_CARD"
    NIK = "NIK"
    NPWP = "NPWP"
    ACCOUNT_NUMBER = "ACCOUNT_NUMBER"
    CREDENTIAL = "CREDENTIAL"
    CVV = "CVV"
    BANK_NAME = "BANK_NAME"
    BANKING_KEYWORD = "BANKING_KEYWORD"


# ─────────────────────────────────────────────
# Data classes
# ─────────────────────────────────────────────

@dataclass
class IndonesianFinancialEntity:
    """A single financial entity detected in text."""

    pattern_type: EntityType
    matched_value: str
    confidence: float
    context_window: str
    start: int
    end: int
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "type": self.pattern_type.value,
            "value": self.matched_value,
            "confidence": self.confidence,
            "context": self.context_window,
            "start": self.start,
            "end": self.end,
            "metadata": self.metadata,
        }


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

_CONTEXT_MAX = 240


def _context_window(text: str, start: int, end: int, size: int = 50) -> str:
    """Return redacted context around the match.

    The window tells an analyst *why* something matched, so it is kept — but it
    is redacted, because it ships inside every entity over an unauthenticated
    endpoint. Returning it raw meant each carefully-masked value travelled
    beside the unmasked source text it came from.

    The window is snapped outward to whole lines *before* redacting. Redaction
    of positional records (`email|password`) is line-anchored, so a window that
    begins mid-line hides the start of a record from those rules and leaves the
    secret on it intact — a window opening at `@company.co.id|Hunter2|...` has
    lost the local part that makes it recognisable as a credential row, so
    nothing matches and the password survives.
    """
    ctx_start = max(0, start - size)
    ctx_end = min(len(text), end + size)
    line_start = text.rfind("\n", 0, ctx_start) + 1
    line_end = text.find("\n", ctx_end)
    if line_end == -1:
        line_end = len(text)
    # Truncate only after redacting — a cut here cannot resurrect a secret.
    return redact(text[line_start:line_end])[:_CONTEXT_MAX]


def _mask_identity(identity: str) -> str:
    """Mask a leaked account identity.

    john@bank.co.id -> j***@bank.co.id · 081234567890 -> 0812****7890

    Entities are served by ``GET /api/v1/threats``, which is unauthenticated, so
    an unmasked value here is a re-publication of the leak. The password half of
    a credential was always masked, but the identity half — the part that
    actually identifies a data subject under UU PDP Pasal 16 — was not.

    The email domain is preserved deliberately: it carries no individual
    identity and is what lets an analyst attribute a leak to an institution.
    """
    local, sep, domain = identity.partition("@")
    if sep:
        return f"{local[:1]}***@{domain}" if local else f"***@{domain}"
    if len(identity) >= 8 and identity.lstrip("+").isdigit():
        return f"{identity[:4]}{'*' * (len(identity) - 8)}{identity[-4:]}"
    return (identity[:1] + "***") if identity else "***"


# ─────────────────────────────────────────────
# Claimed leak volume
# ─────────────────────────────────────────────

_VOLUME_UNITS = {
    "juta": 1_000_000,
    "jt": 1_000_000,
    "ribu": 1_000,
    "rb": 1_000,
    "k": 1_000,
}

# Nouns that make a preceding number a record count rather than a price, a
# date, or a percentage.
_VOLUME_NOUNS = (
    r"baris|record|records|akun|account|accounts|user|users|nasabah|data|"
    r"kartu|combo|combos|entri|entry|entries|row|rows|line|lines|dokumen|"
    r"pelanggan|customer|customers|kredensial|credential|credentials"
)

# Indonesian digit grouping is the inverse of English: "." groups thousands and
# "," is the decimal mark, so "240.000" is 240 thousand and "1,3 juta" is 1.3
# million. Reading these with a naive float() would yield 240.0 and fail on
# "1,3" — which is how a 240k-record dump gets scored as if it held 240.
RE_CLAIMED_VOLUME = re.compile(
    r"(?i)(?<![\d.,])"
    r"(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)"
    r"\s*(juta|jt|ribu|rb|k)?\s*"
    r"(?:" + _VOLUME_NOUNS + r")\b"
)


def _parse_id_number(raw: str) -> float:
    """Parse an Indonesian-formatted number: 240.000 -> 240000, 1,3 -> 1.3."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", raw):
        return float(raw.replace(".", ""))
    return float(raw.replace(",", "."))


def extract_claimed_volume(text: str) -> int | None:
    """Return the largest record count *claimed* in the text, if any.

    Leak posts advertise their own size ("240.000 kartu kredit", "12.450 akun",
    "2 juta nasabah") while showing only a handful of sample rows. Counting the
    detected entities instead therefore measures how many records the poster
    chose to preview, not how many leaked — which systematically under-rates the
    largest and most dangerous dumps.

    This is a *claim* by an untrusted party, not a verified count: a seller has
    every incentive to inflate it, so it feeds the volume multiplier only and is
    surfaced to the analyst as a claim.
    """
    best: int | None = None
    for m in RE_CLAIMED_VOLUME.finditer(text):
        try:
            value = _parse_id_number(m.group(1))
        except ValueError:
            continue
        unit = (m.group(2) or "").lower()
        value *= _VOLUME_UNITS.get(unit, 1)
        count = int(value)
        if best is None or count > best:
            best = count
    return best


def is_degenerate_number(digits: str) -> bool:
    """True for numbers that are placeholders rather than data.

    Luhn is a checksum, not a plausibility test, and it passes some obviously
    fake values: sixteen zeros sum to zero, and zero mod 10 is zero, so
    "0000000000000000" validates as a credit card. Reference numbers, padded
    fields and test fixtures look exactly like this.
    """
    return len(set(digits)) == 1


def luhn_check(number: str) -> bool:
    """Validate a numeric string with the Luhn algorithm."""
    digits = [int(d) for d in number]
    odd_digits = digits[-1::-2]
    even_digits = digits[-2::-2]
    total = sum(odd_digits)
    for d in even_digits:
        total += sum(divmod(d * 2, 10))
    return total % 10 == 0


def validate_nik_date(nik: str) -> bool:
    """Check that digits 7-12 of a NIK encode a valid date (DDMMYY).

    Female citizens have 40 added to the DD part, so DD can be 01-31
    or 41-71.
    """
    if len(nik) < 12:
        return False
    try:
        dd = int(nik[6:8])
        mm = int(nik[8:10])
    except ValueError:
        return False
    if dd > 40:
        dd -= 40
    return 1 <= dd <= 31 and 1 <= mm <= 12


def npwp_checksum_valid(digits: str) -> bool:
    """Validate NPWP using weighted-sum mod-10 checksum.

    NPWP format: XX.XXX.XXX.X-XXX.XXX (15 digits).
    Weights cycle: [4, 3, 2, 7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2].
    The weighted sum mod 10 should equal 0 for a valid NPWP.
    """
    if len(digits) != 15 or not digits.isdigit():
        return False
    weights = [4, 3, 2, 7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    total = sum(int(d) * w for d, w in zip(digits, weights))
    return total % 10 == 0


# ─────────────────────────────────────────────
# Indonesian bank BIN prefixes (first 6 digits)
# ─────────────────────────────────────────────

INDONESIAN_BINS: dict[str, list[str]] = {
    "BRI":     ["405290", "405291", "405292", "520082", "530314", "455633"],
    "BNI":     ["410505", "410506", "521264", "547609"],
    "Mandiri": ["413718", "413719", "461700", "461701", "526422"],
    "BCA":     ["540078", "517562", "455032", "455033"],
    "BSI":     ["427022", "427023"],
    "CIMB":    ["525429", "525430", "405582"],
    "Permata": ["431420", "431421"],
    "Danamon": ["520080", "520081"],
    "Mega":    ["426504", "426505"],
    "BTN":     ["485470", "485471"],
}

_ALL_BINS: set[str] = set()
for _bins in INDONESIAN_BINS.values():
    _ALL_BINS.update(_bins)

# Known Indonesian bank account prefixes (for account number detection)
_BANK_ACCOUNT_PREFIXES: dict[str, list[str]] = {
    "BCA":     ["012", "013", "235"],
    "Mandiri": ["100", "130", "155"],
    "BRI":     ["002", "003", "033"],
    "BNI":     ["009", "015", "018"],
    "BSI":     ["700", "701"],
}


# ─────────────────────────────────────────────
# Compiled regex patterns
# ─────────────────────────────────────────────

# Credit card: 13-19 digit sequences (may contain spaces/dashes)
RE_CREDIT_CARD = re.compile(
    r"(?<!\d)(\d(?:[ -]*\d){12,18})(?!\d)"
)

# NIK: exactly 16 digits (Indonesian National ID)
RE_NIK = re.compile(
    r"(?<!\d)(\d{16})(?!\d)"
)

# NPWP: XX.XXX.XXX.X-XXX.XXX or plain 15-digit
RE_NPWP = re.compile(
    r"(?<!\d)(\d{2}[.]?\d{3}[.]?\d{3}[.]?\d[-]?\d{3}[.]?\d{3})(?!\d)"
)

# Indonesian bank account: 10-16 digits (contextual — near bank keywords).
# The optional word between the label and the digits matters: "Rek BSI:
# 7001234567890" is the ordinary way to write this, and a character class that
# admits only punctuation stops at the bank name and matches nothing.
_ACCOUNT_LABEL = r"(?:rek(?:ening)?|no\.?\s*rek|account|acct|a/c|tabungan|giro)"
RE_BANK_ACCOUNT = re.compile(
    r"(?i)" + _ACCOUNT_LABEL +
    r"[:\s.#-]*"
    r"(?:[A-Za-z]{2,12}[:\s.#-]*)?"
    r"(\d[\d .-]{8,18}\d)"
)

# An account number sitting under an account label is an account number, even
# when its digits happen to satisfy Luhn — roughly one in ten do by chance.
# Without this the card detector claims it first and reports a customer's
# savings account as a leaked credit card, scoring it higher in the process.
RE_ACCOUNT_CONTEXT_BEFORE = re.compile(
    r"(?i)" + _ACCOUNT_LABEL + r"[:\s.#-]*(?:[A-Za-z]{2,12}[:\s.#-]*)?$"
)

# CVV: 3-4 digit code near card context words
RE_CVV = re.compile(
    r"(?i)(?:cvv|cvc|cv2|cvn|security\s*code|kode\s*keamanan)[:\s]*(\d{3,4})\b"
)

# Credential pairs: username/email + password on same or adjacent lines
RE_CREDENTIALS = re.compile(
    r"(?i)(?:user(?:name)?|email|akun|login|id)[:\s=]+(\S+)"
    r"[\s|,;]{0,80}?"
    r"(?:pass(?:word)?|sandi|pin|pwd)[:\s=]+(\S+)"
)

# Combolist record: `email|password` / `email:password` with no labels at all.
# This is the dominant Indonesian credential-dump format, and RE_CREDENTIALS
# cannot see it — that pattern requires the literal words "user"/"password"
# adjacent to the values, whereas a combolist declares its layout once in a
# header ("Format: email|password|bank") and every record after it is
# positional.
#
# The identity field is anchored to either a real email address or an
# Indonesian mobile number (08xx / +628xx), which is what keeps precision up: a
# looser `word<delim>word` rule also matches URLs (`https://...`), timestamps
# (`Date: 2026-03-15`), and section headers. Phone numbers matter as much as
# emails here — Indonesian mobile banking uses the phone number as the user ID,
# so `081234567890|pin123456` is the native m-banking dump format.
#
# Free-form usernames (`rudi_h:pass123`) remain out of reach: no anchor
# distinguishes them from ordinary prose, so they are a known recall limit.
RE_COMBO_RECORD = re.compile(
    r"(?im)^[ \t]*"
    r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|(?:\+62|0)8\d{7,11})"
    r"\s*[|:;]\s*"
    r"([^\s|:;]{4,64})"
)

# Card-dump record: `<card>|<expiry>|<cvv>` by position. Same blind spot as
# above — RE_CVV only fires next to a literal "cvv" token, so it finds nothing
# in dump lines whose format is declared once in a header.
RE_CARD_DUMP_RECORD = re.compile(
    r"(?m)^[ \t]*"
    r"(\d(?:[ -]?\d){12,18})"
    r"\s*\|\s*"
    r"(\d{2}\s*[/\-]\s*\d{2,4})"
    r"\s*\|\s*"
    r"(\d{3,4})(?!\d)"
)

# Expiry date near card context
RE_EXPIRY = re.compile(
    r"(?i)(?:exp(?:iry)?|valid\s*(?:thru|until)|berlaku)[:\s]*"
    r"(\d{2}[/\-]\d{2,4})"
)

# Indonesian bank name mentions
BANK_NAMES = [
    "BRI", "BNI", "Mandiri", "BCA", "BSI", "CIMB Niaga", "CIMB",
    "Permata", "Danamon", "Mega", "BTN", "BTPN", "OCBC NISP",
    "Maybank", "Panin", "Sinarmas", "Bukopin", "Muamalat",
    "Bank Jago", "Bank Neo", "Jenius", "DANA", "OVO", "GoPay",
    "ShopeePay", "LinkAja", "Bank DKI", "Bank Jatim", "Bank Jateng",
    "Bank BJB",
]
RE_BANK_NAMES = re.compile(
    r"(?i)\b(" + "|".join(re.escape(b) for b in BANK_NAMES) + r")\b"
)

# Bank and e-wallet names that are also ordinary Indonesian or English words.
# Matched bare they generate false positives in exactly the text this system
# reads: "MEGA DUMP" is not Bank Mega, and "dana nasabah" (customer *funds*) is
# not the DANA e-wallet. These only count when a banking cue sits immediately
# beside them.
AMBIGUOUS_BANK_NAMES = {"MEGA", "DANA", "PERMATA"}

_BANK_CUE_BEFORE = re.compile(
    r"(?i)\b(bank|rekening|rek|e-?wallet|dompet|saldo|kartu|akun|transfer)"
    r"[\s:.#-]*$"
)
# "bank" belongs here as well as in the before-cue: the qualifier can trail the
# name ("Mega Bank", "Permata Bank") as readily as lead it ("Bank Mega").
_BANK_CUE_AFTER = re.compile(r"(?i)^[\s:.#-]*(bank|syariah|tbk|indonesia)\b")
_CUE_WINDOW = 25

# Common Indonesian banking / threat keywords
BANKING_KEYWORDS = [
    "rekening", "tabungan", "kartu kredit", "kartu debit",
    "internet banking", "mobile banking", "m-banking",
    "transfer", "mutasi", "saldo", "ATM", "PIN",
    "token listrik", "nomor kartu", "kode OTP", "OTP",
    "data nasabah", "bocor", "leak", "dump", "fullz",
    "combolist", "log bank", "carding", "cc live",
    "fresh cc", "valid cc", "credit card",
]
RE_BANKING_KEYWORDS = re.compile(
    r"(?i)\b(" + "|".join(re.escape(k) for k in BANKING_KEYWORDS) + r")\b"
)

RE_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# Credentials embedded in a connection URI: postgres://user:password@host/db.
# The commonest shape of a leaked .env file, which is what the GitHub collector
# hunts for — and invisible to every other rule here, since the secret carries
# no label and the punctuation before the "@" stops the line resembling an
# email or a combolist record.
RE_URI_CREDENTIAL = re.compile(
    r"(?i)\b([a-z][a-z0-9+.-]*://)([^:/@\s]+):([^@/\s]+)@"
)

# Indonesian mobile number. Personal data in its own right under UU PDP, and
# the account identifier for mobile banking — so a leak that pairs it with a
# balance or an OTP is directly actionable against the customer.
RE_ID_PHONE = re.compile(r"(?<![\d+])(?:\+62|62|0)8\d{7,11}(?!\d)")


# ─────────────────────────────────────────────
# Redaction
# ─────────────────────────────────────────────

def redact(text: str) -> str:
    """Strip identifying and secret values out of *text*.

    This is the single redaction path for anything that leaves the process: the
    stored preview, the entity context windows, the webhook payload, and every
    API response. It must run before that text is persisted or served.

    It exists because masking the detected *value* was never sufficient. The
    older rule only understood labelled secrets ("password: x") plus card and
    NIK digits, so a combolist record — `user1@gmail.com|BcaKu2026!`, which
    carries no labels at all — passed through whole, and emails were never
    covered in any form. The result was that the preview, and the 50-char
    context window shipped beside each carefully-masked entity, both
    re-published the leak verbatim over an unauthenticated endpoint. With
    STORE_RAW_CONTENT disabled the preview *is* what gets persisted, so the
    data-minimisation guarantee leaked too.

    Order matters: positional records are redacted before the generic email and
    card rules, because once an email inside a combolist row is masked the row
    no longer matches and its password half would survive.
    """
    # Positional records first — these carry the secret with no label to find.
    text = RE_COMBO_RECORD.sub(
        lambda m: f"{_mask_identity(m.group(1))}|[TERSEMBUNYI]", text
    )
    text = RE_CARD_DUMP_RECORD.sub(
        lambda m: f"{_mask_card_digits(m.group(1))}|{m.group(2)}|***", text
    )
    # Credentials inside connection URIs, before the generic rules — the secret
    # sits between a ":" and an "@" with nothing labelling it.
    text = RE_URI_CREDENTIAL.sub(r"\1\2:[TERSEMBUNYI]@", text)
    # Labelled secrets. API keys and tokens belong here alongside passwords:
    # a leaked live API key is not less sensitive for being called a key.
    text = re.sub(
        # Longer labels first: alternation is leftmost-first, so `pass` listed
        # ahead of `password` would match its prefix and leave `word=secret`
        # exposed. `pass` itself has to be here — it is the abbreviation dumps
        # actually use, and it was missing, so `pass=Mandiri_Secure1` survived
        # redaction while `password=Mandiri_Secure1` did not.
        r"(?i)(password|passphrase|passwd|pass|pwd|pin|kata\s*sandi|sandi"
        r"|kredensial|credential|secret|cvv|cvc|otp"
        r"|api[_-]?key|apikey|token|access[_-]?key|auth)\s*[:=]\s*\S+",
        r"\1: [TERSEMBUNYI]",
        text,
    )
    # Bare identifiers.
    text = RE_EMAIL.sub(lambda m: _mask_identity(m.group(0)), text)
    # Card-length runs, separated or not. The unseparated form was the only one
    # handled here, so `4111 1111 1111 1111` — the way a human actually writes
    # a card — passed through untouched while `4111111111111111` was masked.
    # The scanner already understood both, which made the gap worse than a
    # plain omission: detection saw a card, redaction did not, and the preview
    # this produces is what gets persisted and served unauthenticated.
    text = re.sub(
        r"(?<![\d-])(\d{4})[ -]?(?:\d[ -]?){8,12}(\d{4})(?![\d-])",
        r"\1 •••• •••• \2",
        text,
    )
    text = re.sub(r"(?<!\d)(\d{6})\d{8}(\d{2})(?!\d)", r"\1••••••••\2", text)
    # Phones last: the card and NIK rules above are length-anchored and would
    # otherwise have to compete with a partially masked number.
    text = RE_ID_PHONE.sub(lambda m: _mask_identity(m.group(0)), text)
    return text


def _mask_card_digits(raw: str) -> str:
    digits = re.sub(r"[ -]", "", raw)
    if len(digits) < 10:
        return "*" * len(digits)
    return f"{digits[:6]}{'*' * (len(digits) - 10)}{digits[-4:]}"


# ─────────────────────────────────────────────
# Scanner
# ─────────────────────────────────────────────

class PatternScanner:
    """Scan text and return all detected Indonesian financial entities."""

    def scan(self, text: str) -> List[IndonesianFinancialEntity]:
        """Run all pattern detectors against *text* and return findings."""
        entities: List[IndonesianFinancialEntity] = []
        entities.extend(self._scan_credit_cards(text))
        entities.extend(self._scan_nik(text))
        entities.extend(self._scan_npwp(text))
        entities.extend(self._scan_account_numbers(text))
        entities.extend(self._scan_cvv(text))
        entities.extend(self._scan_credentials(text))
        entities.extend(self._scan_bank_names(text))
        entities.extend(self._scan_banking_keywords(text))
        return entities

    # ── Credit cards ──

    def _scan_credit_cards(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        for m in RE_CREDIT_CARD.finditer(text):
            digits = re.sub(r"[ -]", "", m.group(1))
            if not digits.isdigit() or len(digits) < 13 or len(digits) > 19:
                continue
            if not luhn_check(digits):
                continue
            if is_degenerate_number(digits):
                continue
            # Yield to the account detector when an account label precedes the
            # number: Luhn cannot tell a savings account from a card, and the
            # label can.
            if RE_ACCOUNT_CONTEXT_BEFORE.search(
                text[max(0, m.start(1) - 40):m.start(1)]
            ):
                continue
            bin6 = digits[:6]
            bank = self._bin_to_bank(bin6)
            # Higher confidence for known Indonesian BINs
            confidence = 0.95 if bank else 0.70
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.CREDIT_CARD,
                matched_value=self._mask_card(digits),
                confidence=confidence,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
                metadata={
                    "bank": bank,
                    "bin": bin6,
                    "card_length": len(digits),
                    "network": self._detect_network(digits),
                },
            ))
        return results

    @staticmethod
    def _bin_to_bank(bin6: str) -> str | None:
        for bank, bins in INDONESIAN_BINS.items():
            if bin6 in bins:
                return bank
        return None

    @staticmethod
    def _detect_network(digits: str) -> str:
        first = int(digits[0])
        first2 = int(digits[:2])
        if first == 4:
            return "Visa"
        if 51 <= first2 <= 55:
            return "Mastercard"
        if first2 in (34, 37):
            return "Amex"
        if first2 == 62:
            return "UnionPay"
        if first2 == 36:
            return "Diners"
        if first2 == 35:
            return "JCB"
        return "Unknown"

    @staticmethod
    def _mask_card(digits: str) -> str:
        """Mask all but first 6 and last 4 digits."""
        if len(digits) <= 10:
            return digits[:4] + "*" * (len(digits) - 4)
        return digits[:6] + "*" * (len(digits) - 10) + digits[-4:]

    # ── NIK ──

    def _scan_nik(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        for m in RE_NIK.finditer(text):
            nik = m.group(1)
            # Skip if already captured as a credit card (Luhn-valid 16-digit)
            if luhn_check(nik):
                continue
            if not validate_nik_date(nik):
                continue
            province = int(nik[:2])
            if province < 1 or province > 92:
                continue
            # Check context for NIK-related keywords to boost confidence
            ctx = _context_window(text, m.start(), m.end(), 80).lower()
            has_context = any(kw in ctx for kw in [
                "nik", "ktp", "identitas", "penduduk", "dukcapil",
            ])
            confidence = 0.90 if has_context else 0.70
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.NIK,
                matched_value=nik[:6] + "**********",
                confidence=confidence,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
                metadata={
                    "province_code": nik[:2],
                    "district_code": nik[2:4],
                    "subdistrict_code": nik[4:6],
                    "gender": "female" if int(nik[6:8]) > 40 else "male",
                },
            ))
        return results

    # ── NPWP ──

    def _scan_npwp(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        for m in RE_NPWP.finditer(text):
            raw = m.group(1)
            digits = re.sub(r"[.\- ]", "", raw)
            if len(digits) != 15:
                continue
            has_checksum = npwp_checksum_valid(digits)
            # Check context for NPWP-related keywords
            ctx = _context_window(text, m.start(), m.end(), 80).lower()
            has_context = any(kw in ctx for kw in [
                "npwp", "pajak", "tax", "wajib pajak",
            ])
            if not has_checksum and not has_context:
                continue
            confidence = 0.90 if has_checksum and has_context else (
                0.80 if has_checksum else 0.60
            )
            formatted = (
                f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}.{digits[8]}"
                f"-{digits[9:12]}.{digits[12:]}"
            )
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.NPWP,
                matched_value=formatted,
                confidence=confidence,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
                metadata={
                    "checksum_valid": has_checksum,
                    "taxpayer_code": digits[0:2],
                },
            ))
        return results

    # ── Account numbers ──

    def _scan_account_numbers(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        for m in RE_BANK_ACCOUNT.finditer(text):
            raw = m.group(1)
            digits = re.sub(r"[ .-]", "", raw)
            if not digits.isdigit():
                continue
            if len(digits) < 10 or len(digits) > 16:
                continue
            bank = self._account_to_bank(digits)
            confidence = 0.80 if bank else 0.60
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.ACCOUNT_NUMBER,
                matched_value=digits[:3] + "*" * (len(digits) - 6) + digits[-3:],
                confidence=confidence,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
                metadata={"bank": bank, "length": len(digits)},
            ))
        return results

    @staticmethod
    def _account_to_bank(digits: str) -> str | None:
        prefix3 = digits[:3]
        for bank, prefixes in _BANK_ACCOUNT_PREFIXES.items():
            if prefix3 in prefixes:
                return bank
        return None

    # ── CVV ──

    def _scan_cvv(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        claimed: set[int] = set()
        for m in RE_CVV.finditer(text):
            claimed.add(m.start(1))
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.CVV,
                matched_value="***",
                confidence=0.75,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
            ))

        # Positional dump lines. Requiring the card field to pass Luhn is what
        # separates a real dump record from an arbitrary pipe-delimited row, so
        # confidence is higher here than for a labelled CVV.
        for m in RE_CARD_DUMP_RECORD.finditer(text):
            if m.start(3) in claimed:
                continue
            card_digits = re.sub(r"[ -]", "", m.group(1))
            if not luhn_check(card_digits):
                continue
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.CVV,
                matched_value="***",
                confidence=0.90,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(3),
                end=m.end(3),
                metadata={"format": "card_dump_record"},
            ))
        return results

    # ── Credentials ──

    def _scan_credentials(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        spans: list[tuple[int, int]] = []
        for m in RE_CREDENTIALS.finditer(text):
            username = _mask_identity(m.group(1))
            spans.append((m.start(), m.end()))
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.CREDENTIAL,
                matched_value=f"user={username} pass=***",
                confidence=0.85,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
                metadata={"username": username},
            ))

        for m in RE_COMBO_RECORD.finditer(text):
            # A labelled pair on the same line already covers this record.
            if any(s <= m.start(1) < e for s, e in spans):
                continue
            username = _mask_identity(m.group(1))
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.CREDENTIAL,
                matched_value=f"user={username} pass=***",
                confidence=0.85,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
                metadata={"username": username, "format": "combolist"},
            ))
        return results

    # ── Bank names ──

    @staticmethod
    def _has_bank_cue(text: str, start: int, end: int) -> bool:
        """True if a banking cue sits immediately beside the match."""
        before = text[max(0, start - _CUE_WINDOW):start]
        after = text[end:end + _CUE_WINDOW]
        return bool(_BANK_CUE_BEFORE.search(before) or _BANK_CUE_AFTER.match(after))

    def _scan_bank_names(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        seen: set[str] = set()
        for m in RE_BANK_NAMES.finditer(text):
            name = m.group(1).upper()
            if name in seen:
                continue
            # "MEGA DUMP" is not Bank Mega; "dana nasabah" is not the DANA
            # e-wallet. Require an explicit cue for names that double as
            # ordinary words.
            if name in AMBIGUOUS_BANK_NAMES and not self._has_bank_cue(
                text, m.start(1), m.end(1)
            ):
                continue
            seen.add(name)
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.BANK_NAME,
                matched_value=m.group(1),
                confidence=1.0,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
            ))
        return results

    # ── Banking keywords ──

    def _scan_banking_keywords(self, text: str) -> List[IndonesianFinancialEntity]:
        results: List[IndonesianFinancialEntity] = []
        seen: set[str] = set()
        for m in RE_BANKING_KEYWORDS.finditer(text):
            kw = m.group(1).lower()
            if kw in seen:
                continue
            seen.add(kw)
            results.append(IndonesianFinancialEntity(
                pattern_type=EntityType.BANKING_KEYWORD,
                matched_value=m.group(1),
                confidence=1.0,
                context_window=_context_window(text, m.start(), m.end()),
                start=m.start(),
                end=m.end(),
            ))
        return results
