# EU DORA RoI `xBRL-CSV` & LEI/DPM Gate (`dora-roi-xbrlcsv-gate`)

[![OSS License](https://img.shields.io/static/v1?label=OSS%20License&message=Apache-2.0&color=blue)](LICENSE)
[![Commercial License](https://img.shields.io/static/v1?label=Commercial&message=Enterprise%20%24189%2Fmo&color=purple)](LICENSE-COMMERCIAL.md)
[![Python](https://img.shields.io/static/v1?label=Python&message=3.11%2B&color=blue)](pyproject.toml)

Zero-dependency pre-flight validator for **EU DORA** (`ITS (EU) 2024/2956`, EBA Reporting Framework 4.0) 15-table **Register of Information (RoI)** `xBRL-CSV` submissions, ISO 17442 LEI mod-97-10 checksums, BRIS EUIDs, and ICT third-party contract linkages.

## Features

- **Zero Third-Party Runtime Dependencies**: Pure Python 3.11+ standard library (`dependencies = []`), with optional Rust/PyO3 (`dora_roi_core`) acceleration for ISO 17442 LEI mod-97-10 batch validation.
- **Complete 15-Table DORA RoI Coverage (`B_01.01`..`B_99.01`)**:
  - **OEF & Metadata**: `META-INF/reportPackage.json`, `reports/report.json`, `reports/parameters.csv` (EBA Rule 723), and `reports/FilingIndicators.csv` (EBA Rule 808).
  - **Header & Schema Integrity**: EBA Error 801 trailing comma ghost columns, lowercase DPM columns, and `b_03.03.c0031` exception.
  - **Relational Foreign-Key Graph (EBA Rule 807)**: Cross-table linkage across entities (`B_01`), branches (`B_01.03`), contracts (`B_02`), providers (`B_05`), functions (`B_06`), and assessments (`B_07`).
  - **Typed Formats & Governance**: ISO 17442 LEI mod-97-10, BRIS EUID country prefixes, ISO `YYYY-MM-DD` dates, `B_02.02` contract chronology, `B_05.02` supply chain rank, and `B_06.01` RTO/RPO non-negative integers.
- **CLI (`dora-roi-xbrlcsv-gate`)**: `audit`, `validate`, `inspect`, `rules`, `lei`, `selftest`, `benchmark`, and `version` with `--json` output.
- **MCP 2026-07-28 Stdio Server (`dora-roi-xbrlcsv-gate-mcp`)**: JSON-RPC 2.0 over stdio with strict 4 MiB frame guard and 5 domain tools.
- **Dual-Contour Licensing & WORM Audit Vault**: `Apache-2.0` open-source core + `LICENSE-COMMERCIAL.md` enterprise guard and SQLite WAL SHA-256 WORM ledger.

## Quickstart

```bash
# Run built-in self-test
dora-roi-xbrlcsv-gate selftest --json

# Audit a DORA RoI xBRL-CSV ZIP archive
dora-roi-xbrlcsv-gate audit path/to/dora_roi.zip --json

# Inspect archive structure and row counts
dora-roi-xbrlcsv-gate inspect path/to/dora_roi.zip --json

# List all rules and 15 template schemas
dora-roi-xbrlcsv-gate rules --json

# Start MCP 2026-07-28 stdio server
dora-roi-xbrlcsv-gate-mcp
```

## Development & Verification

```bash
PYTHONPATH=src pytest -W error
ruff check .
mypy --strict src
```

## Licensing

- Open-source core: [Apache-2.0](LICENSE) (see also [NOTICE](NOTICE))
- Commercial Enterprise tier: [LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md)
