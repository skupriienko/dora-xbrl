"""Property-based tests for ISO 17442 LEI mod-97-10 and template normalization."""

from __future__ import annotations

import string

from dora_roi_xbrlcsv_gate import DORA_ROI_TABLES, normalize_template_code, validate_lei_checksum


def _compute_lei_check_digits(body18: str) -> str:
    """Compute canonical ISO 17442 mod-97-10 check digits (02..98) for an 18-char prefix."""
    remainder = 0
    for ch in (body18 + "00").upper():
        if ch.isdigit():
            remainder = (remainder * 10 + (ord(ch) - 48)) % 97
        else:
            val = ord(ch) - 55
            remainder = (remainder * 100 + val) % 97
    check = 98 - remainder
    return f"{check:02d}"


def test_property_lei_check_digit_congruence() -> None:
    """For any 18-char prefix, computed check digits are valid and all valid suffixes are congruent mod 97."""
    prefixes = [
        "5493001KJTIIGC8Y1R",
        "213800WAVVOPS85N22",
        "529900T8BM49AURSDO",
        "969500T40S8X0M2N11",
        "000000000000000000",
        "ZZZZZZZZZZZZZZZZZZ",
    ]
    for prefix in prefixes:
        expected_cd = _compute_lei_check_digits(prefix)
        expected_num = int(expected_cd)
        valid_suffixes: list[int] = []
        for d in range(100):
            cd = f"{d:02d}"
            is_ok = validate_lei_checksum(prefix + cd)
            if is_ok:
                valid_suffixes.append(d)
                assert d % 97 == expected_num % 97
            else:
                assert d % 97 != expected_num % 97
        assert expected_num in valid_suffixes
        assert 1 <= len(valid_suffixes) <= 2


def test_property_lei_single_digit_mutation_detected() -> None:
    """Any single-digit substitution in a numeric position of a valid LEI is detected by mod-97-10."""
    base = "5493001KJTIIGC8Y1R12"
    assert validate_lei_checksum(base) is True
    for pos in range(20):
        if not base[pos].isdigit():
            continue
        for ch in string.digits:
            if ch == base[pos]:
                continue
            mutated = base[:pos] + ch + base[pos + 1 :]
            assert validate_lei_checksum(mutated) is False


def test_property_template_normalization_idempotent() -> None:
    """Normalizing any canonical or legacy template code is idempotent."""
    for canon, spec in DORA_ROI_TABLES.items():
        for variant in (canon, spec["oj_code"], spec["csv_filename"], spec["dry_run_alias"]):
            norm1, _ = normalize_template_code(variant)
            assert norm1 == canon
            norm2, is_leg2 = normalize_template_code(norm1)
            assert norm2 == canon
            assert is_leg2 is False
