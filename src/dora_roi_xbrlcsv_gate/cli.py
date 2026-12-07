"""CLI entrypoint for dora-roi-xbrlcsv-gate."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

from .lei import GleifClient, validate_lei_checksum
from .license_guard import check_license
from .models import DORA_ROI_RULES, DORA_ROI_TABLES, ValidationReport
from .validator import DoraRoiValidator

VERSION = "1.0.0"


def _run_selftest() -> dict[str, Any]:
    """Run deterministic built-in self-tests on LEI and 15-table DORA RoI validator."""
    valid_lei = "5493001KJTIIGC8Y1R12"
    invalid_lei = "5493001KJTIIGC8Y1R99"
    lei_ok = validate_lei_checksum(valid_lei) and not validate_lei_checksum(invalid_lei)

    validator = DoraRoiValidator()
    tables = {
        "b_01.01": [
            {
                "c0010": valid_lei,
                "c0020": "Example Bank EU",
                "c0030": "eba_GA:DE",
                "c0040": "eba_CT:x12",
                "c0050": "DE_BAFIN",
                "c0060": "2025-03-31",
            }
        ],
        "b_02.01": [{"c0010": "CNT-001", "c0020": "eba_CO:qx1", "c0040": "eba_CU:EUR"}],
        "b_05.01": [{"c0010": valid_lei, "c0020": "eba_CT:x21", "c0050": "Cloud Provider"}],
        "b_06.01": [{"c0010": "FN-001", "c0020": "eba_BT:x1", "c0030": "Payments", "c0040": valid_lei}],
        "b_02.02": [
            {
                "c0010": "CNT-001",
                "c0020": valid_lei,
                "c0030": valid_lei,
                "c0040": "eba_CT:x21",
                "c0050": "FN-001",
                "c0060": "eba_TA:x1",
                "c0070": "2025-01-01",
                "c0080": "2026-01-01",
            }
        ],
    }
    pass_report = validator.validate_tables(tables)

    broken_tables = dict(tables)
    broken_tables["b_02.02"] = [
        {
            "c0010": "ORPHAN-CNT",
            "c0020": valid_lei,
            "c0030": valid_lei,
            "c0040": "eba_CT:x21",
            "c0050": "FN-001",
            "c0060": "eba_TA:x1",
            "c0070": "2025-01-01",
        }
    ]
    fail_report = validator.validate_tables(broken_tables)

    all_ok = lei_ok and pass_report.valid and (not fail_report.valid)
    return {
        "ok": all_ok,
        "checks": {
            "lei_mod97": lei_ok,
            "valid_tables_pass": pass_report.valid,
            "orphan_fk_caught": not fail_report.valid,
        },
        "version": VERSION,
    }


def _print_report(report: ValidationReport, *, as_json: bool) -> int:
    if as_json:
        print(report.to_json(indent=2))
    else:
        status = "PASS" if report.valid else "FAIL"
        print(
            f"[{status}] tables={len(report.tables_checked)} rows={report.total_rows} "
            f"errors={report.error_count} warnings={report.warning_count} ({report.elapsed_ms} ms)"
        )
        for issue in report.issues:
            print(f"  - {issue.severity.value} [{issue.code}] {issue.table}: {issue.message}")
    return 0 if report.valid else 1


def main(argv: list[str] | None = None) -> int:
    """Run the DORA RoI CLI."""
    parser = argparse.ArgumentParser(
        prog="dora-roi-xbrlcsv-gate",
        description="EU DORA RoI xBRL-CSV & LEI/DPM Pre-Flight Gate",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd_name in ("audit", "validate"):
        p_cmd = sub.add_parser(cmd_name, help="Audit/validate a DORA RoI ZIP archive")
        p_cmd.add_argument("zip_path", type=Path, help="Path to RoI ZIP archive")
        p_cmd.add_argument("--json", action="store_true", help="Output JSON report")

    p_inspect = sub.add_parser("inspect", help="Inspect a DORA RoI ZIP archive structure and row counts")
    p_inspect.add_argument("zip_path", type=Path, help="Path to RoI ZIP archive")
    p_inspect.add_argument("--json", action="store_true", help="Output JSON summary")

    p_rules = sub.add_parser("rules", help="List DORA RoI validation rules and 15 template specs")
    p_rules.add_argument("--json", action="store_true", help="Output JSON rules catalog")

    p_selftest = sub.add_parser("selftest", help="Run built-in deterministic self-test")
    p_selftest.add_argument("--json", action="store_true", help="Output JSON self-test result")

    p_version = sub.add_parser("version", help="Show version and license status")
    p_version.add_argument("--json", action="store_true", help="Output JSON version info")

    p_lei = sub.add_parser("lei", help="Validate an ISO 17442 LEI checksum (and optionally query GLEIF)")
    p_lei.add_argument("lei", type=str, help="20-character LEI")
    p_lei.add_argument("--live", action="store_true", help="Query live GLEIF API v1")
    p_lei.add_argument("--json", action="store_true", help="Output JSON result")

    p_bench = sub.add_parser("benchmark", help="Run LEI validation benchmark")
    p_bench.add_argument("--iterations", type=int, default=1000)
    p_bench.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)

    if args.command in ("audit", "validate"):
        validator = DoraRoiValidator()
        report = validator.validate_zip_file(args.zip_path)
        return _print_report(report, as_json=bool(args.json))

    if args.command == "inspect":
        validator = DoraRoiValidator()
        summary = validator.inspect_zip_bytes(args.zip_path.read_bytes())
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"zip_valid={summary.get('valid_zip')} tables={summary.get('table_count', 0)} "
                f"rows={summary.get('total_rows', 0)}"
            )
            for tname, info in summary.get("tables", {}).items():
                print(f"  - {tname} ({info['oj_code']}): {info['rows']} row(s)")
        return 0 if summary.get("valid_zip") else 1

    if args.command == "rules":
        if args.json:
            print(
                json.dumps(
                    {
                        "rule_count": len(DORA_ROI_RULES),
                        "rules": DORA_ROI_RULES,
                        "template_count": len(DORA_ROI_TABLES),
                        "templates": DORA_ROI_TABLES,
                    },
                    indent=2,
                )
            )
        else:
            print(f"DORA RoI Rules ({len(DORA_ROI_RULES)}):")
            for rule in DORA_ROI_RULES:
                print(f"  - [{rule['code']}] ({rule['eba_ref']}, {rule['scope']}): {rule['description']}")
            print(f"\nTemplates ({len(DORA_ROI_TABLES)}):")
            for tname, spec in DORA_ROI_TABLES.items():
                print(f"  - {tname} ({spec['oj_code']}): {spec['name']}")
        return 0

    if args.command == "selftest":
        res = _run_selftest()
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"selftest={'PASS' if res['ok'] else 'FAIL'} checks={res['checks']}")
        return 0 if res["ok"] else 1

    if args.command == "version":
        lic = check_license()
        payload = {"name": "dora-roi-xbrlcsv-gate", "version": VERSION, "license": lic.to_dict()}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"dora-roi-xbrlcsv-gate {VERSION} ({lic.tier})")
        return 0

    if args.command == "lei":
        if args.live:
            lei_res = asyncio.run(GleifClient().check_lei(args.lei))
            print(lei_res.to_json(indent=2))
            return 0 if lei_res.checksum_valid else 1
        ok = validate_lei_checksum(args.lei)
        print(json.dumps({"lei": args.lei.strip().upper(), "checksum_valid": ok}))
        return 0 if ok else 1

    if args.command == "benchmark":
        sample_lei = "5493001KJTIIGC8Y1R12"
        t0 = time.perf_counter()
        for _ in range(args.iterations):
            validate_lei_checksum(sample_lei)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        bench_payload = {
            "iterations": args.iterations,
            "total_ms": round(elapsed_ms, 3),
            "avg_latency_ms": round(elapsed_ms / max(args.iterations, 1), 6),
        }
        print(json.dumps(bench_payload, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
