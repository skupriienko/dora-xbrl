"""Shared fixtures for 5-tier DORA RoI xBRL-CSV test suite."""

from __future__ import annotations

import csv
import io
import json
import zipfile

from dora_xbrl.models import CANONICAL_OJ_TEMPLATE_CODES

VALID_LEI = "5493001KJTIIGC8Y1R12"


def build_valid_15_tables() -> dict[str, list[dict[str, str]]]:
    """Build a valid 15-table DORA RoI dataset conforming to ITS (EU) 2024/2956."""
    return {
        "b_01.01": [
            {
                "c0010": VALID_LEI,
                "c0020": "Example Bank EU",
                "c0030": "eba_GA:DE",
                "c0040": "eba_CT:x12",
                "c0050": "DE_BAFIN",
                "c0060": "2025-03-31",
            }
        ],
        "b_01.02": [
            {
                "c0010": VALID_LEI,
                "c0020": "Example Bank EU",
                "c0030": "eba_GA:DE",
                "c0040": "eba_CT:x12",
                "c0050": "eba_ZZ:x1",
                "c0060": VALID_LEI,
                "c0070": "2025-01-17",
            }
        ],
        "b_01.03": [
            {
                "c0010": "BR-FR-01",
                "c0020": VALID_LEI,
                "c0030": "Paris Branch",
                "c0040": "eba_GA:FR",
            }
        ],
        "b_02.01": [
            {
                "c0010": "CNT-001",
                "c0020": "eba_CO:qx1",
                "c0030": "",
                "c0040": "eba_CU:EUR",
                "c0050": "120000",
            }
        ],
        "b_02.02": [
            {
                "c0010": "CNT-001",
                "c0020": VALID_LEI,
                "c0030": VALID_LEI,
                "c0040": "eba_CT:x21",
                "c0050": "FN-001",
                "c0060": "eba_TA:x1",
                "c0070": "2025-01-01",
                "c0080": "2026-01-01",
            }
        ],
        "b_02.03": [{"c0010": "CNT-001", "c0020": "CNT-001"}],
        "b_03.01": [{"c0010": "CNT-001", "c0020": VALID_LEI}],
        "b_03.02": [{"c0010": "CNT-001", "c0020": VALID_LEI, "c0030": "eba_CT:x21"}],
        "b_03.03": [{"c0010": "CNT-001", "c0020": VALID_LEI, "c0031": "1"}],
        "b_04.01": [{"c0010": "CNT-001", "c0020": VALID_LEI, "c0030": "eba_ZZ:x1", "c0040": "BR-FR-01"}],
        "b_05.01": [
            {
                "c0010": VALID_LEI,
                "c0020": "eba_CT:x21",
                "c0030": "DE1234567",
                "c0040": "eba_qCO:qx2001",
                "c0050": "CloudCorp GmbH",
                "c0080": "eba_GA:DE",
            }
        ],
        "b_05.02": [
            {
                "c0010": "CNT-001",
                "c0020": "eba_TA:S01",
                "c0030": VALID_LEI,
                "c0040": "eba_CT:x21",
                "c0050": "1",
            }
        ],
        "b_06.01": [
            {
                "c0010": "FN-001",
                "c0020": "eba_BT:x1",
                "c0030": "Core Payments",
                "c0040": VALID_LEI,
                "c0070": "2025-01-17",
                "c0080": "4",
                "c0090": "1",
            }
        ],
        "b_07.01": [
            {
                "c0010": "CNT-001",
                "c0020": VALID_LEI,
                "c0030": "eba_CT:x21",
                "c0040": VALID_LEI,
                "c0070": "2025-02-01",
                "c0080": "2025-03-01",
            }
        ],
        "b_99.01": [{"c0010": "Single line definition"}],
    }


def _rows_to_csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    cols = list(rows[0].keys())
    writer = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def build_valid_zip_bytes(
    *,
    override_files: dict[str, str] | None = None,
    omit_files: set[str] | None = None,
) -> bytes:
    """Build a valid EBA xBRL-CSV DORA RoI ZIP archive in memory."""
    tables = build_valid_15_tables()
    files: dict[str, str] = {
        "META-INF/reportPackage.json": json.dumps(
            {"documentInfo": {"documentType": "https://xbrl.org/report-package/2023"}}
        ),
        "reports/report.json": json.dumps({"documentInfo": {"documentType": "https://xbrl.org/2021/xbrl-csv"}}),
        "reports/parameters.csv": (
            f"name,value\nentityID,lei:{VALID_LEI}\nrefPeriod,2025-03-31\nbaseCurrency,iso4217:EUR\n"
        ),
        "reports/FilingIndicators.csv": "templateID,reported\n"
        + "\n".join(f"{code},true" for code in CANONICAL_OJ_TEMPLATE_CODES)
        + "\n",
    }
    for tname, rows in tables.items():
        files[f"reports/{tname}.csv"] = _rows_to_csv(rows)

    if omit_files:
        for key in omit_files:
            files.pop(key, None)
    if override_files:
        files.update(override_files)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path, content in files.items():
            zf.writestr(path, content.encode("utf-8"))
    return buf.getvalue()
