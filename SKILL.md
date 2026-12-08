---
name: dora-xbrl
description: Zero-dependency EU DORA (ITS (EU) 2024/2956) 15-table Register of Information xBRL-CSV, Foreign-Key, EUID & ISO 17442 LEI pre-flight validator with CLI and MCP 2026-07-28 stdio server.
---

# `dora-xbrl`

Pre-flight validator for EU DORA Register of Information (RoI) xBRL-CSV submissions (`B_01.01`..`B_99.01`), EBA Error 801/Rule 723/Rule 807/Rule 808 checks, ISO 17442 LEI mod-97-10 checksums, BRIS EUIDs, and ICT third-party contract linkages.

## CLI Usage

```bash
dora-xbrl audit path/to/dora_roi.zip --json
dora-xbrl inspect path/to/dora_roi.zip --json
dora-xbrl rules --json
dora-xbrl lei 5493001KJTIIGC8Y1R12 --json
dora-xbrl selftest --json
dora-xbrl version --json
```

## MCP Server (`2026-07-28` stdio JSON-RPC 2.0)

Start via `dora-xbrl-mcp` (4 MiB frame guard). Exposed tools:
- `dora_validate_lei`: Single or batch ISO 17442 LEI mod-97-10 validation.
- `dora_validate_tables`: Validate in-memory DORA RoI tables (`B_01.01`..`B_99.01`).
- `dora_audit_zip`: Validate a DORA RoI ZIP archive (`zip_path` or `zip_base64`).
- `dora_inspect_zip`: Inspect OEF metadata, parameters, and table row counts.
- `dora_list_rules`: List deterministic DORA RoI validation rules and 15 template schemas.

## Python API

```python
from dora_xbrl import DoraRoiValidator, validate_lei_checksum

assert validate_lei_checksum("5493001KJTIIGC8Y1R12")
report = DoraRoiValidator().validate_zip_file("dora_roi.zip")
```
