"""Example: Validate a sample ITS (EU) 2024/2956 DORA RoI dataset in memory."""

from dora_roi_xbrlcsv_gate import DoraRoiValidator


def main() -> None:
    lei = "5493001KJTIIGC8Y1R12"
    tables = {
        "B_01.01": [
            {
                "c0010": lei,
                "c0020": "Example Bank EU",
                "c0030": "eba_GA:DE",
                "c0040": "eba_CT:x12",
                "c0050": "DE_BAFIN",
                "c0060": "2025-03-31",
            }
        ],
        "B_02.01": [{"c0010": "CNT-001", "c0020": "eba_CO:qx1", "c0030": "", "c0040": "eba_CU:EUR", "c0050": "120000"}],
        "B_05.01": [{"c0010": lei, "c0020": "eba_qCO:qx2000", "c0050": "CloudCorp GmbH", "c0080": "eba_GA:DE"}],
        "B_05.02": [
            {
                "c0010": "CNT-001",
                "c0020": "eba_TA:S01",
                "c0030": lei,
                "c0040": "eba_qCO:qx2000",
                "c0050": "1",
            }
        ],
    }
    report = DoraRoiValidator().validate_tables(tables)
    print(f"Valid: {report.valid} | Rows: {report.total_rows} | Errors: {report.error_count} | {report.elapsed_ms} ms")


if __name__ == "__main__":
    main()
