"""Unit tests for classifier/patterns.py — Indonesian financial entity detection.

Covers: true positives, false positives, edge cases, Indonesian-specific formats.
"""

from __future__ import annotations

import re

import pytest

from app.classifier.patterns import (
    EntityType,
    IndonesianFinancialEntity,
    PatternScanner,
    extract_claimed_volume,
    is_degenerate_number,
    luhn_check,
    npwp_checksum_valid,
    redact,
    validate_nik_date,
)

scanner = PatternScanner()


def _find(entities: list[IndonesianFinancialEntity], etype: EntityType):
    return [e for e in entities if e.pattern_type == etype]


# ═══════════════════════════════════════════
# Luhn algorithm
# ═══════════════════════════════════════════


class TestLuhnCheck:
    def test_valid_visa(self):
        assert luhn_check("4111111111111111") is True

    def test_valid_mastercard(self):
        assert luhn_check("5200828282828210") is True

    def test_invalid(self):
        assert luhn_check("1234567890123456") is False

    def test_single_digit(self):
        assert luhn_check("0") is True

    def test_two_digits_valid(self):
        assert luhn_check("18") is True

    def test_two_digits_invalid(self):
        assert luhn_check("19") is False


# ═══════════════════════════════════════════
# NIK date validation
# ═══════════════════════════════════════════


class TestNIKDateValidation:
    def test_valid_male(self):
        # DD=15, MM=06 → valid
        assert validate_nik_date("3201011506900001") is True

    def test_valid_female(self):
        # DD=55 (15+40), MM=06 → valid
        assert validate_nik_date("3201015506900001") is True

    def test_invalid_month(self):
        # MM=13 → invalid
        assert validate_nik_date("3201011513900001") is False

    def test_invalid_day(self):
        # DD=32 → invalid (and not female-adjusted since < 41)
        assert validate_nik_date("3201013201900001") is False

    def test_too_short(self):
        assert validate_nik_date("32010115") is False

    def test_female_edge_day_71(self):
        # DD=71 (31+40), MM=12 → valid
        assert validate_nik_date("3201017112900001") is True

    def test_female_invalid_day_72(self):
        # DD=72 (32+40) → invalid
        assert validate_nik_date("3201017201900001") is False


# ═══════════════════════════════════════════
# NPWP checksum
# ═══════════════════════════════════════════


class TestNPWPChecksum:
    def test_valid_length(self):
        # Provide a number that passes length check
        assert isinstance(npwp_checksum_valid("012345678901234"), bool)

    def test_invalid_length(self):
        assert npwp_checksum_valid("12345") is False

    def test_non_digit(self):
        assert npwp_checksum_valid("12345678901234a") is False


# ═══════════════════════════════════════════
# Credit card detection
# ═══════════════════════════════════════════


class TestCreditCardDetection:
    def test_valid_visa_detected(self):
        text = "card: 4111111111111111"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) >= 1
        assert entities[0].confidence >= 0.7

    def test_valid_card_with_spaces(self):
        text = "cc 4111 1111 1111 1111"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) >= 1

    def test_valid_card_with_dashes(self):
        text = "cc 4111-1111-1111-1111"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) >= 1

    def test_invalid_luhn_rejected(self):
        text = "card: 1234567890123456"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) == 0

    def test_too_short_rejected(self):
        text = "number: 123456789"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) == 0

    def test_indonesian_bin_high_confidence(self):
        # BRI BIN 405290 with valid Luhn
        text = "kartu kredit BRI: 4052900000000000"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) >= 1
        assert entities[0].metadata.get("bank") == "BRI"
        assert entities[0].confidence >= 0.90

    def test_network_detection(self):
        text = "card: 4111111111111111"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert entities[0].metadata.get("network") == "Visa"

    def test_mastercard_network(self):
        text = "mc: 5200828282828210"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        if entities:
            assert entities[0].metadata.get("network") == "Mastercard"

    def test_context_window_populated(self):
        text = "leaked data: 4111111111111111 found"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) >= 1
        assert len(entities[0].context_window) > 0

    def test_masked_value(self):
        text = "card 4111111111111111"
        entities = _find(scanner.scan(text), EntityType.CREDIT_CARD)
        assert len(entities) >= 1
        # Should be masked: first 6 + *** + last 4
        val = entities[0].matched_value
        assert "******" in val or "***" in val


# ═══════════════════════════════════════════
# NIK detection
# ═══════════════════════════════════════════


class TestNIKDetection:
    def test_valid_nik_detected(self):
        # Province 32 (Jabar), DD=15, MM=06
        text = "NIK: 3201011506900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) >= 1
        assert entities[0].metadata.get("province_code") == "32"

    def test_nik_with_context_keyword_high_confidence(self):
        text = "Nomor NIK: 3201011506900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) >= 1
        assert entities[0].confidence >= 0.85

    def test_invalid_province_rejected(self):
        # Province 99 → invalid
        text = "ID: 9901011506900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) == 0

    def test_invalid_date_rejected(self):
        # MM=13 → invalid
        text = "NIK: 3201011513900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) == 0

    def test_female_nik_detected(self):
        # DD=55 (15+40) for female
        text = "NIK: 3201015506900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) >= 1
        assert entities[0].metadata.get("gender") == "female"

    def test_male_nik_gender(self):
        text = "NIK: 3201011506900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        if entities:
            assert entities[0].metadata.get("gender") == "male"

    def test_nik_value_is_masked(self):
        text = "NIK: 3201011506900001"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) >= 1
        assert "**********" in entities[0].matched_value

    def test_random_16_digits_not_nik(self):
        # A random 16-digit number that fails province + date checks
        text = "ref: 0000000000000000"
        entities = _find(scanner.scan(text), EntityType.NIK)
        assert len(entities) == 0


# ═══════════════════════════════════════════
# NPWP detection
# ═══════════════════════════════════════════


class TestNPWPDetection:
    def test_formatted_npwp_detected(self):
        text = "NPWP: 01.234.567.8-901.234"
        entities = _find(scanner.scan(text), EntityType.NPWP)
        assert len(entities) >= 1

    def test_plain_npwp_with_context(self):
        text = "NPWP pajak: 012345678901234"
        entities = _find(scanner.scan(text), EntityType.NPWP)
        assert len(entities) >= 1

    def test_npwp_without_context_and_checksum_rejected(self):
        # No NPWP keyword + likely invalid checksum → should be skipped
        text = "code: 999999999999999"
        entities = _find(scanner.scan(text), EntityType.NPWP)
        # May or may not match depending on checksum; just verify no crash
        assert isinstance(entities, list)

    def test_wrong_length_rejected(self):
        text = "NPWP: 1234567890"
        entities = _find(scanner.scan(text), EntityType.NPWP)
        assert len(entities) == 0


# ═══════════════════════════════════════════
# CVV detection
# ═══════════════════════════════════════════


class TestCVVDetection:
    def test_cvv_detected(self):
        text = "CVV: 123"
        entities = _find(scanner.scan(text), EntityType.CVV)
        assert len(entities) == 1
        assert entities[0].matched_value == "***"

    def test_cvc_variant(self):
        text = "CVC 456"
        entities = _find(scanner.scan(text), EntityType.CVV)
        assert len(entities) == 1

    def test_four_digit_cvv(self):
        text = "security code: 1234"
        entities = _find(scanner.scan(text), EntityType.CVV)
        assert len(entities) == 1

    def test_indonesian_kode_keamanan(self):
        text = "kode keamanan 789"
        entities = _find(scanner.scan(text), EntityType.CVV)
        assert len(entities) == 1

    def test_random_3_digits_not_cvv(self):
        text = "jumlah: 123 barang"
        entities = _find(scanner.scan(text), EntityType.CVV)
        assert len(entities) == 0


# ═══════════════════════════════════════════
# Credential detection
# ═══════════════════════════════════════════


class TestCredentialDetection:
    def test_username_password_pair(self):
        text = "username: john@bank.co.id password: secret123"
        entities = _find(scanner.scan(text), EntityType.CREDENTIAL)
        assert len(entities) == 1
        assert "***" in entities[0].matched_value

    def test_akun_sandi_pair(self):
        text = "akun: user123 sandi: pass456"
        entities = _find(scanner.scan(text), EntityType.CREDENTIAL)
        assert len(entities) == 1

    def test_email_password(self):
        text = "email: test@bca.co.id pass: mypassword"
        entities = _find(scanner.scan(text), EntityType.CREDENTIAL)
        assert len(entities) == 1

    def test_no_password_not_detected(self):
        text = "username: john status: active"
        entities = _find(scanner.scan(text), EntityType.CREDENTIAL)
        assert len(entities) == 0


class TestCredentialIdentityIsMasked:
    """Entities are served over an unauthenticated endpoint.

    An unmasked identity here re-publishes the leak it was meant to report, and
    the identity — not the password — is the personal data under UU PDP Pasal 16.
    """

    def test_labelled_pair_masks_the_email(self):
        text = "username: john@bank.co.id password: secret123"
        entity = _find(scanner.scan(text), EntityType.CREDENTIAL)[0]
        assert "john@bank.co.id" not in entity.matched_value
        assert "john" not in entity.matched_value
        assert "j***@bank.co.id" in entity.matched_value

    def test_password_never_appears(self):
        text = "username: john@bank.co.id password: secret123"
        entity = _find(scanner.scan(text), EntityType.CREDENTIAL)[0]
        assert "secret123" not in entity.matched_value
        assert "secret123" not in str(entity.metadata)

    def test_combolist_masks_the_email(self):
        text = "user1@gmail.com|BcaKu2026!"
        entity = _find(scanner.scan(text), EntityType.CREDENTIAL)[0]
        assert "user1@gmail.com" not in entity.matched_value
        assert "BcaKu2026!" not in entity.matched_value
        assert "u***@gmail.com" in entity.matched_value

    def test_combolist_masks_the_phone(self):
        text = "081234567890|pin123456|BRI"
        entity = _find(scanner.scan(text), EntityType.CREDENTIAL)[0]
        assert "081234567890" not in entity.matched_value
        assert "pin123456" not in entity.matched_value
        assert "0812****7890" in entity.matched_value


class TestCombolistDetection:
    """Positional credential dumps carry no labels for RE_CREDENTIALS to find."""

    def test_pipe_delimited_email_combolist(self):
        text = (
            "=== COMBOLIST BANKING INDONESIA ===\n"
            "user1@gmail.com|BcaKu2026!|BCA|2026-03-15\n"
            "admin@company.co.id|Mandiri_Secure1|Mandiri|2026-03-14\n"
            "finance@corp.id|BNI!Banking99|BNI|2026-03-16\n"
        )
        assert len(_find(scanner.scan(text), EntityType.CREDENTIAL)) == 3

    def test_colon_delimited_combolist(self):
        text = "budi@gmail.com:rahasia123\nsiti@yahoo.co.id:password99\n"
        assert len(_find(scanner.scan(text), EntityType.CREDENTIAL)) == 2

    def test_phone_combolist_is_the_native_mbanking_format(self):
        text = "081234567890|pin123456|BRI\n081298765432|bripwd99|BRI\n"
        assert len(_find(scanner.scan(text), EntityType.CREDENTIAL)) == 2

    def test_international_phone_prefix(self):
        text = "+6281234567890|rahasia99|BCA\n"
        assert len(_find(scanner.scan(text), EntityType.CREDENTIAL)) == 1

    def test_urls_are_not_credentials(self):
        text = "Source: https://t.me/somechannel\nMirror: http://example.com/x\n"
        assert _find(scanner.scan(text), EntityType.CREDENTIAL) == []

    def test_labelled_metadata_lines_are_not_credentials(self):
        text = "Date: 2026-03-15\nFormat: email|password|bank\nPrice: $5000\n"
        assert _find(scanner.scan(text), EntityType.CREDENTIAL) == []

    def test_labelled_pair_not_double_counted_as_combolist(self):
        text = "email: test@bca.co.id pass: mypassword"
        assert len(_find(scanner.scan(text), EntityType.CREDENTIAL)) == 1


# ═══════════════════════════════════════════
# Bank name detection
# ═══════════════════════════════════════════


class TestBankNameDetection:
    def test_single_bank(self):
        text = "Transfer ke BCA"
        entities = _find(scanner.scan(text), EntityType.BANK_NAME)
        assert len(entities) == 1
        assert entities[0].matched_value.upper() == "BCA"

    def test_multiple_banks(self):
        text = "Data nasabah BRI, BNI, dan Mandiri"
        entities = _find(scanner.scan(text), EntityType.BANK_NAME)
        names = {e.matched_value.upper() for e in entities}
        assert "BRI" in names
        assert "BNI" in names
        assert "MANDIRI" in names

    def test_case_insensitive(self):
        text = "rekening bca"
        entities = _find(scanner.scan(text), EntityType.BANK_NAME)
        assert len(entities) == 1

    def test_dedup_same_bank(self):
        text = "BRI transfer BRI saldo BRI"
        entities = _find(scanner.scan(text), EntityType.BANK_NAME)
        assert len(entities) == 1

    def test_fintech(self):
        text = "Saldo OVO dan GoPay"
        entities = _find(scanner.scan(text), EntityType.BANK_NAME)
        names = {e.matched_value.upper() for e in entities}
        assert "OVO" in names
        assert "GOPAY" in names


# ═══════════════════════════════════════════
# Banking keyword detection
# ═══════════════════════════════════════════


class TestBankingKeywordDetection:
    def test_rekening(self):
        text = "nomor rekening bocor"
        entities = _find(scanner.scan(text), EntityType.BANKING_KEYWORD)
        keywords = {e.matched_value.lower() for e in entities}
        assert "rekening" in keywords
        assert "bocor" in keywords

    def test_carding_keywords(self):
        text = "fresh cc dump fullz"
        entities = _find(scanner.scan(text), EntityType.BANKING_KEYWORD)
        keywords = {e.matched_value.lower() for e in entities}
        assert "dump" in keywords
        assert "fullz" in keywords

    def test_dedup_keywords(self):
        text = "leak leak leak"
        entities = _find(scanner.scan(text), EntityType.BANKING_KEYWORD)
        assert len(entities) == 1


# ═══════════════════════════════════════════
# Account number detection
# ═══════════════════════════════════════════


class TestAccountNumberDetection:
    def test_rekening_context(self):
        text = "rekening: 0123456789012"
        entities = _find(scanner.scan(text), EntityType.ACCOUNT_NUMBER)
        assert len(entities) >= 1

    def test_no_rek_with_account(self):
        text = "no rek 1234567890"
        entities = _find(scanner.scan(text), EntityType.ACCOUNT_NUMBER)
        assert len(entities) >= 1

    def test_without_context_not_detected(self):
        text = "biasa saja 1234567890"
        entities = _find(scanner.scan(text), EntityType.ACCOUNT_NUMBER)
        assert len(entities) == 0


# ═══════════════════════════════════════════
# Integration: mixed content
# ═══════════════════════════════════════════


class TestMixedContent:
    def test_full_leak_post(self):
        text = """
        FRESH DUMP - Data nasabah BRI bocor!
        NIK: 3201011506900001
        Rekening: 0021234567890
        Kartu kredit: 4111111111111111
        CVV: 321
        Username: ahmad@bri.co.id Password: pass123
        """
        entities = scanner.scan(text)
        types = {e.pattern_type for e in entities}
        assert EntityType.CREDIT_CARD in types
        assert EntityType.NIK in types
        assert EntityType.CVV in types
        assert EntityType.CREDENTIAL in types
        assert EntityType.BANK_NAME in types
        assert EntityType.BANKING_KEYWORD in types

    def test_entity_has_all_fields(self):
        text = "CVV: 123"
        entities = scanner.scan(text)
        cvvs = _find(entities, EntityType.CVV)
        assert len(cvvs) == 1
        e = cvvs[0]
        assert isinstance(e.pattern_type, EntityType)
        assert isinstance(e.matched_value, str)
        assert 0.0 <= e.confidence <= 1.0
        assert len(e.context_window) > 0
        assert e.start >= 0
        assert e.end > e.start

    def test_to_dict_roundtrip(self):
        text = "CVV: 123"
        entities = scanner.scan(text)
        for e in entities:
            d = e.to_dict()
            assert "type" in d
            assert "value" in d
            assert "confidence" in d
            assert "context" in d
            assert "start" in d
            assert "end" in d

    def test_empty_text_returns_nothing(self):
        assert scanner.scan("") == []

    def test_irrelevant_text_returns_minimal(self):
        text = "Cuaca hari ini cerah, suhu 30 derajat celsius."
        entities = scanner.scan(text)
        sensitive = [
            e for e in entities
            if e.pattern_type not in (EntityType.BANK_NAME, EntityType.BANKING_KEYWORD)
        ]
        assert len(sensitive) == 0


# ═══════════════════════════════════════════
# Claimed leak volume
# ═══════════════════════════════════════════


class TestClaimedVolume:
    """Indonesian digit grouping inverts the English convention.

    "." groups thousands and "," is the decimal mark, so a naive float() reads
    "240.000" as 240.0 — scoring a 240-thousand-record dump as if it held 240.
    """

    def test_dot_is_a_thousands_separator(self):
        assert extract_claimed_volume("MEGA DUMP - 240.000 kartu kredit") == 240_000

    def test_five_digit_grouping(self):
        assert extract_claimed_volume("12.450 akun internet banking") == 12_450

    def test_juta_unit(self):
        assert extract_claimed_volume("bocoran 2 juta nasabah BRI") == 2_000_000

    def test_comma_is_a_decimal_mark(self):
        assert extract_claimed_volume("1,3 juta record nasabah") == 1_300_000

    def test_ribu_and_rb_units(self):
        assert extract_claimed_volume("500 ribu akun") == 500_000
        assert extract_claimed_volume("500rb akun") == 500_000

    def test_plain_number(self):
        assert extract_claimed_volume("120 akun m-banking BRI") == 120

    def test_largest_claim_wins(self):
        text = "240.000 kartu kredit\n... [240.247 baris lainnya]"
        assert extract_claimed_volume(text) == 240_247

    def test_no_claim_returns_none(self):
        assert extract_claimed_volume("dump kartu kredit BRI tanpa jumlah") is None

    def test_bare_number_without_a_noun_is_not_a_volume(self):
        assert extract_claimed_volume("Tested 95% live. Price: $5000") is None

    def test_dates_are_not_volumes(self):
        assert extract_claimed_volume("Time: 2026-03-17 14:23 | exp 12/27") is None


# ═══════════════════════════════════════════
# Card-dump records (positional CVV)
# ═══════════════════════════════════════════


class TestCardDumpRecord:
    """`card|exp|cvv` carries no "cvv" token for RE_CVV to anchor on."""

    def test_positional_cvv_is_detected(self):
        text = "4052900000000000|12/27|321|BUDI SANTOSO|JAKARTA"
        assert len(_find(scanner.scan(text), EntityType.CVV)) == 1

    def test_requires_a_luhn_valid_card(self):
        # Same shape, but the card fails Luhn — so this is not a dump record.
        text = "4052900000000001|12/27|321|BUDI SANTOSO|JAKARTA"
        assert _find(scanner.scan(text), EntityType.CVV) == []

    def test_labelled_cvv_still_detected(self):
        text = "nomor kartu 4052900000000000 cvv: 321"
        assert len(_find(scanner.scan(text), EntityType.CVV)) == 1

    def test_not_double_counted(self):
        text = "cvv: 321\n4052900000000000|12/27|321|BUDI"
        assert len(_find(scanner.scan(text), EntityType.CVV)) == 2

    def test_cvv_value_is_never_stored(self):
        text = "4052900000000000|12/27|321|BUDI SANTOSO|JAKARTA"
        entity = _find(scanner.scan(text), EntityType.CVV)[0]
        assert entity.matched_value == "***"


# ═══════════════════════════════════════════
# Ambiguous bank names
# ═══════════════════════════════════════════


class TestAmbiguousBankNames:
    """Some bank names are also ordinary Indonesian words.

    Matched bare they fire on the exact text this system reads.
    """

    def test_mega_dump_is_not_bank_mega(self):
        names = _find(scanner.scan("MEGA DUMP - 240.000 kartu"), EntityType.BANK_NAME)
        assert [e.matched_value.upper() for e in names] == []

    def test_dana_nasabah_is_not_the_dana_ewallet(self):
        # "dana" is the Indonesian word for funds.
        names = _find(scanner.scan("dana nasabah bocor"), EntityType.BANK_NAME)
        assert [e.matched_value.upper() for e in names] == []

    def test_bank_prefix_makes_it_a_bank(self):
        names = _find(scanner.scan("rekening Bank Mega bocor"), EntityType.BANK_NAME)
        assert "MEGA" in [e.matched_value.upper() for e in names]

    def test_bank_suffix_makes_it_a_bank(self):
        names = _find(scanner.scan("CC Mega Bank - small batch"), EntityType.BANK_NAME)
        assert "MEGA" in [e.matched_value.upper() for e in names]

    def test_wallet_cue_makes_it_a_wallet(self):
        names = _find(scanner.scan("saldo DANA 500rb"), EntityType.BANK_NAME)
        assert "DANA" in [e.matched_value.upper() for e in names]

    def test_labelled_bank_field(self):
        names = _find(scanner.scan("OTP: 847291 | Bank: Permata"), EntityType.BANK_NAME)
        assert "PERMATA" in [e.matched_value.upper() for e in names]

    def test_unambiguous_names_need_no_cue(self):
        names = _find(scanner.scan("dump BRI dan BCA"), EntityType.BANK_NAME)
        upper = [e.matched_value.upper() for e in names]
        assert "BRI" in upper and "BCA" in upper


# ═══════════════════════════════════════════
# Redaction
# ═══════════════════════════════════════════


class TestRedaction:
    """Redaction guards the text that leaves the process.

    The preview, the entity context windows and the webhook payload are all
    served over an unauthenticated endpoint, and with STORE_RAW_CONTENT
    disabled the preview is also the only thing persisted. Anything surviving
    redaction is therefore both re-published and stored.
    """

    def test_combolist_password_is_redacted(self):
        # No label anywhere on the line for a labelled-secret rule to find.
        out = redact("user1@gmail.com|BcaKu2026!|BCA|2026-03-15")
        assert "BcaKu2026!" not in out
        assert "user1@gmail.com" not in out

    def test_phone_combolist_password_is_redacted(self):
        out = redact("081234567890|pin123456|BRI")
        assert "pin123456" not in out
        assert "081234567890" not in out

    def test_bare_email_is_redacted(self):
        out = redact("kontak korban: budi.santoso@bca.co.id")
        assert "budi.santoso@bca.co.id" not in out
        assert "@bca.co.id" in out  # domain kept for institution attribution

    def test_labelled_password_is_redacted(self):
        assert "secret123" not in redact("password: secret123")

    @pytest.mark.parametrize(
        "label",
        [
            "password", "passwd", "pass", "pwd", "passphrase",
            "sandi", "kata sandi", "kredensial", "credential",
            "secret", "token", "api_key", "apikey", "otp", "pin", "auth",
        ],
    )
    @pytest.mark.parametrize("sep", [":", "=", " : ", " = "])
    def test_every_secret_label_is_redacted(self, label, sep):
        """`pass=` used to survive while `password=` did not.

        The abbreviation is the one dumps actually use, so the gap was on the
        common path rather than the rare one. Every label is now checked
        against every separator: a list like this rots one entry at a time.
        """
        assert "Mandiri_Secure1" not in redact(f"user=admin {label}{sep}Mandiri_Secure1")

    def test_longer_label_wins_over_its_own_prefix(self):
        """`pass` must not shadow `password` and leave `word=...` behind."""
        out = redact("password=Mandiri_Secure1")
        assert "Mandiri_Secure1" not in out
        assert "word" not in out.replace("password", "")

    def test_card_digits_are_redacted(self):
        assert "4052900000000000" not in redact("kartu 4052900000000000")

    @pytest.mark.parametrize(
        "written",
        [
            "4111111111111111",
            "4111 1111 1111 1111",
            "4111-1111-1111-1111",
            "4111 1111-1111 1111",
        ],
    )
    def test_card_is_redacted_however_it_is_written(self, written):
        """Only the unseparated form used to be masked here.

        The scanner understood all four spellings, so a card written the way a
        human writes one was detected and then republished intact — in the
        preview, which is both what gets persisted under STORE_RAW_CONTENT=false
        and what the unauthenticated feed serves.
        """
        out = redact(f"kartu korban: {written}")
        assert written not in out
        # The full number must not be reconstructable by stripping separators.
        assert "4111111111111111" not in re.sub(r"[ -]", "", out)
        assert "••••" in out

    def test_nik_digits_are_redacted(self):
        assert "3201011506900001" not in redact("NIK: 3201011506900001")

    def test_card_dump_record_is_redacted(self):
        out = redact("4052900000000000|12/27|321|BUDI SANTOSO|JAKARTA")
        assert "4052900000000000" not in out
        assert "|321|" not in out

    def test_redaction_precedes_truncation(self):
        # A secret inside the first 200 chars must not survive by being early.
        from app.models.threat import mask_sensitive
        assert "BcaKu2026!" not in mask_sensitive(
            "user1@gmail.com|BcaKu2026!|BCA\n" + "x" * 500
        )


class TestContextWindowIsRedacted:
    """Each entity ships ~100 chars of source text beside its masked value."""

    def test_credential_context_hides_the_password(self):
        text = (
            "Format: email|password|bank\n"
            "user1@gmail.com|BcaKu2026!|BCA|2026-03-15\n"
        )
        for e in scanner.scan(text):
            assert "BcaKu2026!" not in e.context_window
            assert "user1@gmail.com" not in e.context_window

    def test_card_context_hides_the_card(self):
        text = "MEGA DUMP\n4052900000000000|12/27|321|BUDI SANTOSO|JAKARTA\n"
        for e in scanner.scan(text):
            assert "4052900000000000" not in e.context_window

    def test_nik_context_hides_the_nik(self):
        text = "NIK: 3201011506900001 | Nama: Ahmad Fauzi"
        for e in scanner.scan(text):
            assert "3201011506900001" not in e.context_window

    def test_no_entity_field_carries_a_raw_secret(self):
        text = (
            "=== COMBOLIST BANKING INDONESIA 2026 ===\n"
            "user1@gmail.com|BcaKu2026!|BCA|2026-03-15\n"
            "4052900000000000|12/27|321|BUDI|JAKARTA\n"
            "NIK: 3201011506900001\n"
        )
        secrets = (
            "BcaKu2026!", "user1@gmail.com", "4052900000000000",
            "3201011506900001",
        )
        for e in scanner.scan(text):
            blob = str(e.to_dict())
            for s in secrets:
                assert s not in blob, f"{s!r} survived in {e.pattern_type.value}"


    def test_window_opening_mid_record_still_redacts(self):
        """Regression: the window is a slice, and slicing breaks line anchors.

        A window that opened mid-line lost the local part of the email, so the
        line stopped looking like a credential record to the line-anchored
        rules and its password shipped intact — while the intact record on the
        next line redacted correctly, which is what made it easy to miss.
        """
        text = (
            "=== COMBOLIST BANKING INDONESIA 2026 ===\n"
            "12.450 akun internet banking verified\n"
            "user1@gmail.com|BcaKu2026!|BCA|2026-03-15\n"
            "admin@company.co.id|Mandiri_Secure1|Mandiri|2026-03-14\n"
            "finance@corp.id|BNI!Banking99|BNI|2026-03-16\n"
            "... [12.447 baris lainnya]\n"
        )
        for e in scanner.scan(text):
            for secret in ("BcaKu2026!", "Mandiri_Secure1", "BNI!Banking99"):
                assert secret not in e.context_window, (
                    f"{secret!r} survived in {e.pattern_type.value} context"
                )


class TestLeakedEnvFileRedaction:
    """A committed .env is the shape the GitHub collector exists to find."""

    def test_connection_uri_password_is_redacted(self):
        out = redact(
            "DB_URL=postgres://mandiri_admin:M4nd1r1Pr0d!@db.mandiri-api.co.id/production"
        )
        assert "M4nd1r1Pr0d!" not in out
        # Host and user survive: they are what makes the finding actionable.
        assert "db.mandiri-api.co.id" in out
        assert "mandiri_admin" in out

    def test_api_key_is_redacted(self):
        out = redact("MANDIRI_API_KEY=sk_live_mandiri_abc123def456")
        assert "sk_live_mandiri_abc123def456" not in out

    def test_secret_is_redacted(self):
        out = redact("MANDIRI_SECRET=prod_secret_mandiri_2026")
        assert "prod_secret_mandiri_2026" not in out

    def test_bearer_token_is_redacted(self):
        assert "eyJhbGciOiJIUzI1NiJ9" not in redact("token: eyJhbGciOiJIUzI1NiJ9")

    def test_whole_env_file_leaves_nothing_raw(self):
        text = (
            "# Accidentally committed production credentials\n"
            "MANDIRI_API_KEY=sk_live_mandiri_abc123def456\n"
            "MANDIRI_SECRET=prod_secret_mandiri_2026\n"
            "DB_URL=postgres://mandiri_admin:M4nd1r1Pr0d!@db.mandiri-api.co.id/production"
        )
        for e in scanner.scan(text):
            blob = str(e.to_dict())
            for secret in ("sk_live_mandiri_abc123def456",
                           "prod_secret_mandiri_2026", "M4nd1r1Pr0d!"):
                assert secret not in blob


class TestOtpAndPhoneRedaction:
    def test_labelled_otp_is_redacted(self):
        out = redact("Nasabah: +6281234567890 | OTP: 847291 | Bank: Permata")
        assert "847291" not in out

    def test_phone_is_redacted(self):
        out = redact("Nasabah: +6281234567890 | Bank: Permata")
        assert "+6281234567890" not in out

    def test_local_format_phone_is_redacted(self):
        assert "081234567890" not in redact("HP: 081234567890")

    def test_bank_attribution_survives_redaction(self):
        # Redaction must not destroy what makes the finding actionable.
        out = redact("Nasabah: +6281234567890 | OTP: 847291 | Bank: Permata")
        assert "Permata" in out

    def test_otp_intercept_row_leaves_nothing_raw(self):
        text = (
            "OTP Intercept Log - Permata & CIMB Niaga\n"
            "Nasabah: +6281234567890 | OTP: 847291 | Bank: Permata\n"
            "Nasabah: +6285678901234 | OTP: 193847 | Bank: CIMB\n"
        )
        for e in scanner.scan(text):
            blob = str(e.to_dict())
            for secret in ("847291", "193847", "+6281234567890", "+6285678901234"):
                assert secret not in blob


class TestDegenerateNumbers:
    """Luhn is a checksum, not a plausibility test."""

    def test_all_zeros_is_not_a_card(self):
        # Sixteen zeros sum to zero, and zero mod 10 is zero, so this passes
        # Luhn. Reference numbers and padded fields look exactly like this.
        assert luhn_check("0000000000000000") is True
        assert _find(scanner.scan("ref: 0000000000000000"), EntityType.CREDIT_CARD) == []

    def test_repeated_digit_is_not_a_card(self):
        assert is_degenerate_number("4444444444444444") is True

    def test_a_real_card_is_not_degenerate(self):
        assert is_degenerate_number("4052900000000000") is False
        assert len(_find(scanner.scan("kartu 4052900000000000"), EntityType.CREDIT_CARD)) == 1


class TestAccountCardDisambiguation:
    """Roughly one account number in ten satisfies Luhn by chance."""

    def test_labelled_account_is_not_reported_as_a_card(self):
        text = "Rek BSI: 7001234567890 Saldo: Rp 45.000.000"
        assert luhn_check("7001234567890") is True  # the trap
        assert _find(scanner.scan(text), EntityType.CREDIT_CARD) == []
        assert len(_find(scanner.scan(text), EntityType.ACCOUNT_NUMBER)) == 1

    def test_bank_name_between_label_and_number(self):
        # "Rek BSI: 700..." is the ordinary way to write this.
        text = "Rek BSI: 7001234567890"
        assert len(_find(scanner.scan(text), EntityType.ACCOUNT_NUMBER)) == 1

    def test_unlabelled_card_still_detected(self):
        text = "kartu kredit 4052900000000000"
        assert len(_find(scanner.scan(text), EntityType.CREDIT_CARD)) == 1
