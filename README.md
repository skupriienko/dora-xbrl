# `dora-xbrl`

![Version](https://img.shields.io/badge/version-1.0.1-blue)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

**EU DORA Register of Information (RoI) xBRL-CSV Gate** — Catch EU DORA (ITS 2024/2956) 15-table Register of Information failures before NCA submission. Validates xBRL-CSV foreign keys, EUIDs, and ISO 17442 LEI checksums offline.

## The Problem: DORA RoI Rejections Before NCA Submission

Financial entities face National Competent Authority rejections when DORA Register of Information xBRL-CSV exports contain broken foreign keys across the 15 templates or invalid ISO 17442 LEI mod-97-10 checksums. Fixing schema errors at filing time stalls regulatory reporting.

## Quickstart

Install editable or from source in Python 3.11+:

```bash
pip install -e .
dora-xbrl selftest --json
python examples/validate_sample_roi.py
```

Key capabilities:

- **Zero Runtime Python Dependencies:** Runs on Python `>=3.11` standard library.
- **Deterministic Validation:** Repeatable pass/fail outputs suited for CI/CD gates and pre-flight audits.
- **Pure Safe Rust Acceleration:** Uses `#![forbid(unsafe_code)]` Rust core with automatic Python fallback.
- **MCP Server (`dora-xbrl-mcp`):** Exposes deterministic validation tools over stdio MCP.

## Technical Architecture & Specialist Reference

See [docs/spec.md](docs/spec.md) for the full technical specification, schema rules, and exit codes.

- `src/dora_xbrl/__init__.py`: Public Python API (19 exported symbols).
- `src/dora_xbrl/cli.py`: CLI entrypoint supporting `inspect, rules, selftest, version, lei, benchmark` subcommands.
- `src/dora_xbrl/mcp_server.py`: Stdio MCP server entrypoint (`dora-xbrl-mcp`).
- `rust/`: Pure Safe Rust (`#![forbid(unsafe_code)]`) crate for hot-path checks.
- `examples/validate_sample_roi.py`: Runnable end-to-end verification script.
- `tests/`: Unit, integration, property, and mutation/fuzz test suites.

## Competitive Comparison Matrix

| Dimension | `dora-xbrl` | `Arelle` (`arelleCmdLine`) | `Regnology` | `Workiva` |
| :--- | :---: | :---: | :---: | :---: |
| Local-First / Offline | Yes (zero-egress) | Yes (CLI / Docker) | Enterprise cloud/on-prem | Cloud GRC platform |
| Runtime Dependencies | Zero (`stdlib` + Safe Rust) | Python + XML/XBRL stack | Commercial platform | Enterprise GRC SaaS |
| 15-Table RoI Foreign Keys + LEI mod-97-10 | Built-in | Via EBA DPM taxonomy | Built-in | Via GRC connectors |
| Stdio MCP Server | Built-in (`dora-xbrl-mcp`) | None | None | None |
| Full EBA DPM Formula Linkbase Exec | Partial (structural pre-flight) | Official reference engine | Full regulatory suite | Workflow + exports |

See [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md) for full profiles and citations covering Regulation (EU) 2022/2554, Commission Implementing Regulation (EU) 2024/2956, EBA DPM 4.0, and OIM 1.0 xBRL-CSV.

## When NOT to Use

- **Not an NCA/EBA Portal Submitter:** Validates RoI tables locally; it does not upload packages to BaFin, ACPR, or EBA gateways.
- **Not a Live GLEIF Sync Daemon:** Runs deterministic offline LEI checksum checks unless explicitly given a GLEIF snapshot.
- **Not a Vendor Risk Management Suite:** Focuses on ITS (EU) 2024/2956 structural and referential integrity.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
