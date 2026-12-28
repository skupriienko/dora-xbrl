# `dora-xbrl` Architecture

## Overview

`dora-xbrl` is a zero-dependency, offline pre-flight validation gate for **EU DORA Register of Information (RoI)** filings under **Regulation (EU) 2022/2554** (Article 28(3)) and **Commission Implementing Regulation (EU) 2024/2956**. It validates **xBRL-CSV** (Open Information Model / OIM 1.0) packages across the 15 interconnected RoI templates (`B_01.01` through `B_99.01`), verifying foreign-key referential integrity, EUID formatting, and **ISO 17442 LEI** mod-97-10 checksums before submission to National Competent Authorities (NCAs).

The Python 3.11+ package (`dependencies = []`) exposes 19 public API symbols, a 6-subcommand CLI (`inspect`, `rules`, `selftest`, `version`, `lei`, `benchmark`), and a stdio MCP server (`dora-xbrl-mcp`). Hot-path validation checks are accelerated by a Pure Safe Rust (`#![forbid(unsafe_code)]`) crate under `rust/` with automatic pure-Python fallback.

## Dual-Plane System Architecture

```text
  DORA RoI xBRL-CSV Package (ZIP / reports/report.json / b_01.01..b_99.01.csv)
                                       |
                                       v
  +------------------------------------------------------------------------+
  |         Public Surface: CLI (dora-xbrl) | Python SDK | MCP             |
  |  inspect | rules | selftest | version | lei | benchmark | dora-xbrl-mcp|
  +------------------------------------+-----------------------------------+
                                       |
                                       v
  +------------------------------------------------------------------------+
  |           Pre-Flight Validation Pipeline (Zero-Egress)                 |
  |  1. Package layout (META-INF/reportPackage.json, report.json)          |
  |  2. 15-table RoI schema & primary-key completeness checks              |
  |  3. Cross-table foreign-key referential integrity                      |
  |  4. ISO 17442 LEI mod-97-10 checksum + EUID syntax verification        |
  |  [rust/: #![forbid(unsafe_code)] core]  |  [Pure-Python fallback]      |
  +------------------------------------+-----------------------------------+
                                       |
                                       v
       Deterministic JSON Audit Report & CI/CD Exit Code (0 / non-zero)
```

## Module & Symbol Responsibilities

| Path / Component | Key Symbols / Commands | Responsibility |
| :--- | :--- | :--- |
| `src/dora_xbrl/__init__.py` | `19` exported Python API symbols | Stable programmatic interface for embedding DORA RoI pre-flight checks in internal ETL pipelines. |
| `src/dora_xbrl/cli.py` | `inspect`, `rules`, `selftest`, `version`, `lei`, `benchmark` | Deterministic CLI with `--json` output for CI/CD gates and compliance automation. |
| `src/dora_xbrl/mcp_server.py` | `dora-xbrl-mcp` | Exposes bounded local validation tools over stdio JSON-RPC 2.0 with zero network egress. |
| `rust/` | Pure Safe Rust crate (`#![forbid(unsafe_code)]`) | Accelerates hot-path LEI mod-97-10 checksum and table validation with automatic Python fallback. |
| `examples/validate_sample_roi.py` | Runnable quickstart | Demonstrates end-to-end offline validation of a sample DORA RoI package. |
| `tests/` | Unit, integration, property, mutation/fuzz | Comprehensive verification suite (`pytest -v --strict-markers`, `[tool.mutmut]`). |

## xBRL-CSV Package Structure Checked

```text
  LEI_IND_CC_DORA_YYYY-MM-DD_timestamp.zip
  └── LEI_IND_CC_DORA_YYYY-MM-DD_timestamp/
      ├── META-INF/
      │   └── reportPackage.json
      └── reports/
          ├── report.json
          ├── parameters.csv
          ├── FilingIndicators.csv
          └── b_01.01.csv ... b_99.01.csv
```

## Core Validation Layers

1. **Archive & Manifest Integrity:** Verifies required directory layout (`META-INF/reportPackage.json`, `reports/report.json`, `parameters.csv`, `FilingIndicators.csv`).
2. **Primary Keys & Formatting:** Ensures DPM key fields are populated, dates adhere to `YYYY-MM-DD`, monetary figures are unscaled absolute units, and closed-list enums follow EBA prefix conventions.
3. **Cross-Table Foreign Keys:** Confirms ICT third-party providers and contractual arrangements referenced in downstream tables exist in their parent identification templates across the 15 RoI tables.
4. **ISO 17442 LEI Checksum:** Runs deterministic offline mod-97-10 validation on every 20-character Legal Entity Identifier without querying live GLEIF endpoints.

## AIAG-VDA FMEA Table

| Failure Mode | Potential Effect | Severity | Cause | Occurrence | Detection | Mitigation |
| :--- | :--- | :---: | :--- | :---: | :--- | :--- |
| Invalid ISO 17442 LEI checksum | Immediate NCA gateway rejection | 9 | Manual typo or stale vendor spreadsheet | 4 | `dora-xbrl lei` mod-97-10 check | Fail closed with exact table/row diagnostic before filing |
| Broken foreign key across 15 RoI tables | EBA cross-table rule failure | 9 | Orphaned contract or ICT provider ID | 4 | Referential integrity audit | Validate parent-child keys across all populated templates |
| Malformed `reportPackage.json` / ZIP nesting | Package rejected prior to business rules | 8 | Manual ZIP re-packing | 3 | Archive layout check | Validate folder/manifest structure in `inspect` |
| Sensitive vendor contract data leaked | Regulatory / confidentiality breach | 9 | Uploading draft RoI to third-party web validator | 3 | Zero-egress design | Execute 100% locally with zero outbound HTTP calls |
| Rust crate not compiled on host | Runtime failure in Python-only CI | 4 | Installed without Cargo toolchain | 4 | Fallback router | Transparent pure-Python fallback preserving identical results |

## Operational Boundaries & Non-Goals

- **Not an NCA/EBA Portal Submitter:** Validates RoI packages locally; does not transmit filings to BaFin, ACPR, Central Bank of Ireland, or EBA gateways.
- **Not a Live GLEIF Sync Daemon:** Performs offline ISO 17442 checksum validation unless explicitly provided a local GLEIF snapshot.
- **Not a Full Taxonomy Formula Engine:** For complete EBA DPM 4.0 XBRL formula linkbase execution, run **`Arelle`** (`arelleCmdLine`) alongside `dora-xbrl`.

## Verification Strategy

- `pytest -v --strict-markers` runs unit, integration, property, and mutation/fuzz test suites (`[tool.mutmut]` targets `src/dora_xbrl`).
- `ruff check .` (`line-length = 120`, rules `E,F,W,I,UP,B,SIM,S`) and `mypy --strict` enforce code hygiene and security checks.
- `dora-xbrl selftest --json` provides an instant offline health verification.

## Compatibility & Runtime Matrix

| Environment | Support | Notes |
| :--- | :--- | :--- |
| Python 3.11–3.13 | Primary | Zero third-party runtime dependencies (`dependencies = []`) |
| Rust Core (`rust/`) | Optional | `#![forbid(unsafe_code)]` native acceleration |
| CLI & MCP (`dora-xbrl-mcp`) | Supported | Deterministic `--json` output and stdio JSON-RPC 2.0 |
| Air-Gapped / Bank CI | Supported | Zero external telemetry or network access |

## Detailed Rule Categories

- **Archive Structure:** Verifies root ZIP naming, nested directory symmetry, `META-INF/reportPackage.json`, and `reports/report.json`.
- **Filing Indicators:** Confirms `FilingIndicators.csv` declares populated templates cleanly with valid `true`/`false` values.
- **Entity Identifiers:** Validates ISO 17442 20-character LEI mod-97-10 checksums offline via `dora-xbrl lei`.
- **EUID Format:** Checks European Unique Identifier syntax for ICT third-party providers without an LEI.
- **Cross-Table Referential Integrity:** Ensures contractual arrangement IDs and provider references resolve across all 15 RoI templates (`B_01.01`–`B_99.01`).
- **Date & Monetary Formatting:** Flags non-`YYYY-MM-DD` dates and scaled monetary values where EBA DPM 4.0 expects absolute currency units.
- **Closed-List Enumerations:** Checks EBA taxonomy prefixes on enumerated columns.
- **Deterministic Exit Codes:** Returns structured JSON diagnostics suited for automated CI/CD gates.
- **Zero Egress:** Processes confidential supplier/contract registers strictly inside the caller's environment.
- **Safe Subprocess Handling:** Optional Rust worker runs with `#![forbid(unsafe_code)]` and zero external network calls.
- **Typing & Security:** Ships `py.typed`, passes `mypy --strict`, and enables Ruff security rules (`S`).
- **Mutation Testing:** `[tool.mutmut]` targets `src/dora_xbrl` to verify negative-case rule coverage.
- **CLI Ergonomics:** 6 subcommands (`inspect`, `rules`, `selftest`, `version`, `lei`, `benchmark`).
- **MCP Ergonomics:** `dora-xbrl-mcp` exposes bounded local validation tools over stdio JSON-RPC 2.0.
- **Dual Licensing:** Apache-2.0 (`LICENSE`, `NOTICE`) with commercial enterprise terms (`LICENSE-COMMERCIAL.md`).
