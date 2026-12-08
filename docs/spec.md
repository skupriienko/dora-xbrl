# `dora-xbrl` Specification (v1.0.1)

## Overview

Catch EU DORA (ITS 2024/2956) 15-table Register of Information failures before NCA submission. Validates xBRL-CSV foreign keys, EUIDs, and ISO 17442 LEI checksums offline.

## Problem Statement

Financial entities face National Competent Authority rejections when DORA Register of Information xBRL-CSV exports contain broken foreign keys across the 15 templates or invalid ISO 17442 LEI mod-97-10 checksums. Fixing schema errors at filing time stalls regulatory reporting.

## Public Python API (`dora_xbrl`)

- `CANONICAL_OJ_TEMPLATE_CODES`
- `DORA_ROI_RULES`
- `DORA_ROI_TABLES`
- `CsvTable`
- `DoraRoiValidator`
- `GleifClient`
- `LeiCheckResult`
- `LicenseStatus`
- `LicenseVault`
- `RuleSpec`
- `Severity`
- `ValidationIssue`
- `ValidationReport`
- `batch_find_invalid_leis`
- `check_license`
- `normalize_template_code`
- `require_pro_license`
- `validate_dora_roi_foreign_keys`
- `validate_lei_checksum`

## CLI Interface

Primary entrypoint: `dora-xbrl`

Subcommands:

- `inspect`
- `rules`
- `selftest`
- `version`
- `lei`
- `benchmark`

Exit codes:
- `0`: Validation passed or informational command succeeded.
- `1`: Validation failed (errors detected) or invalid arguments.

## MCP Server

Run `dora-xbrl-mcp` for stdio Model Context Protocol integration.

## Rust Acceleration

Includes a Pure Safe Rust (`#![forbid(unsafe_code)]`) crate under `rust/` with deterministic Python fallback.

## Security & Determinism

- Zero `#![forbid(unsafe_code)]` violations across Python and Rust sources.
- Zero hardcoded credentials or secret tokens.
- Offline-first deterministic validation by default.
