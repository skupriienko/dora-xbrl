"""Unit tests for LEI mod-97-10, template normalization, OEF rules, license_guard, and WORM vault."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

from conftest import VALID_LEI, build_valid_15_tables, build_valid_zip_bytes

from dora_roi_xbrlcsv_gate import (
    CANONICAL_OJ_TEMPLATE_CODES,
    DORA_ROI_TABLES,
    DoraRoiValidator,
    LicenseVault,
    batch_find_invalid_leis,
    check_license,
    normalize_template_code,
    require_pro_license,
    validate_lei_checksum,
)
from dora_roi_xbrlcsv_gate.license_guard import verify_signed_token


def test_lei_checksum_valid_and_invalid() -> None:
    assert validate_lei_checksum(VALID_LEI) is True
    assert validate_lei_checksum(VALID_LEI.lower()) is True
    assert validate_lei_checksum("5493001KJTIIGC8Y1R99") is False
    assert validate_lei_checksum("INVALID_LEI") is False
    assert validate_lei_checksum("5493001KJTIIGC8Y1R1A") is False


def test_batch_find_invalid_leis() -> None:
    indices = batch_find_invalid_leis([VALID_LEI, "BAD", VALID_LEI, "5493001KJTIIGC8Y1R99"])
    assert indices == [1, 3]


def test_template_code_normalization() -> None:
    assert len(DORA_ROI_TABLES) == 15
    assert len(CANONICAL_OJ_TEMPLATE_CODES) == 15
    assert normalize_template_code("B_01.01") == ("b_01.01", False)
    assert normalize_template_code("b_05.02.csv") == ("b_05.02", False)
    assert normalize_template_code("RT.03.03") == ("b_03.03", True)
    assert normalize_template_code("UNKNOWN_99") == (None, False)


def test_valid_15_table_dataset_passes() -> None:
    report = DoraRoiValidator().validate_tables(build_valid_15_tables())
    assert report.valid is True
    assert report.error_count == 0
    assert len(report.tables_checked) == 15


def test_valid_zip_archive_passes_and_inspects() -> None:
    payload = build_valid_zip_bytes()
    validator = DoraRoiValidator()
    report = validator.validate_zip_bytes(payload)
    assert report.valid is True
    assert report.error_count == 0
    summary = validator.inspect_zip_bytes(payload)
    assert summary["valid_zip"] is True
    assert summary["table_count"] == 15
    assert summary["has_report_package_json"] is True
    assert summary["has_report_json"] is True
    assert summary["has_parameters_csv"] is True
    assert summary["has_filing_indicators_csv"] is True


def test_license_guard_and_worm_vault(tmp_path: Path) -> None:
    default_status = check_license(enforce=False)
    assert default_status.valid is True
    assert default_status.tier == "community_apache2"

    denied = check_license(token="", enforce=True)
    assert denied.valid is False

    secret = "unit-test-secret"
    payload = "org:example-bank"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    token = f"{payload}.{sig}"
    assert verify_signed_token(token, secret) is True
    allowed = require_pro_license(token=token, signing_secret=secret, enforce=True)
    assert allowed.valid is True
    assert allowed.tier == "commercial_enterprise"

    vault = LicenseVault(tmp_path / "vault.db")
    vault.record_validation("a" * 64, True, 15, 0)
    vault.record_validation("b" * 64, False, 15, 2)
    assert vault.verify_worm_chain() is True
    summary = vault.get_audit_summary()
    assert summary["total_validations"] == 2
    assert summary["passed_validations"] == 1
