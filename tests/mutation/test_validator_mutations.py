"""Mutation tests verifying every DORA RoI defect flips validation from PASS to FAIL."""

from __future__ import annotations

import pytest
from conftest import build_valid_15_tables, build_valid_zip_bytes

from dora_roi_xbrlcsv_gate import DoraRoiValidator


@pytest.mark.parametrize(
    ("table", "col", "bad_value", "expected_code"),
    [
        ("b_01.03", "c0020", "5493001KJTIIGC8Y1R99", "ORPHAN_ENTITY_FK"),
        ("b_02.02", "c0010", "CNT-ORPHAN", "ORPHAN_CONTRACT_FK"),
        ("b_02.02", "c0030", "UNKNOWN-PROV", "ORPHAN_PROVIDER_FK"),
        ("b_02.02", "c0050", "FN-ORPHAN", "ORPHAN_FUNCTION_FK"),
        ("b_05.01", "c0030", "ZZ12345", "INVALID_EUID_FORMAT"),
        ("b_02.02", "c0080", "2024-01-01", "CONTRACT_END_BEFORE_START"),
        ("b_05.02", "c0050", "2", "MISSING_SUBCONTRACTOR_LINK_FOR_RANK"),
        ("b_06.01", "c0080", "-5", "INVALID_RTO_RPO_HOURS"),
        ("b_99.01", "c0010", "line1\nline2", "MULTILINE_CELL_FORBIDDEN"),
    ],
)
def test_mutation_table_defects_caught(table: str, col: str, bad_value: str, expected_code: str) -> None:
    tables = build_valid_15_tables()
    tables[table][0][col] = bad_value
    report = DoraRoiValidator().validate_tables(tables)
    assert report.valid is False
    assert any(issue.code == expected_code for issue in report.issues)


def test_mutation_zip_eba_801_723_808_caught() -> None:
    validator = DoraRoiValidator()

    # Trailing comma header (EBA Error 801)
    bad_801 = build_valid_zip_bytes(
        override_files={"reports/b_01.01.csv": "c0010,c0020,c0030,c0040,c0050,c0060,\n"}
    )
    rep_801 = validator.validate_zip_bytes(bad_801)
    assert rep_801.valid is False
    assert any(i.code == "EBA_ERROR_801_TRAILING_COMMA_HEADER" for i in rep_801.issues)

    # Bad parameters.csv header (EBA Rule 723)
    bad_723 = build_valid_zip_bytes(
        override_files={"reports/parameters.csv": "param,val\nrefPeriod,2025-03-31\n"}
    )
    rep_723 = validator.validate_zip_bytes(bad_723)
    assert rep_723.valid is False
    assert any(i.code == "RULE_723_INVALID_PARAMETERS_HEADER" for i in rep_723.issues)

    # Reported=false but has data (EBA Rule 808)
    bad_808 = build_valid_zip_bytes(
        override_files={
            "reports/FilingIndicators.csv": "templateID,reported\nB_01.01,false\n"
        }
    )
    rep_808 = validator.validate_zip_bytes(bad_808)
    assert rep_808.valid is False
    assert any(i.code == "RULE_808_UNREPORTED_TABLE_HAS_DATA" for i in rep_808.issues)
