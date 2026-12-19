"""Deterministic 15-table DORA RoI (ITS (EU) 2024/2956) xBRL-CSV validator (pure stdlib)."""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import time
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .lei import validate_lei_checksum
from .models import (
    CANONICAL_OJ_TEMPLATE_CODES,
    DORA_ROI_TABLES,
    CsvTable,
    Severity,
    TableSpec,
    ValidationIssue,
    ValidationReport,
    normalize_template_code,
)

TableInput = CsvTable | list[dict[str, str]]

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_EUID_RE = re.compile(r"^[A-Z]{2}[A-Z0-9._-]{2,30}$")
_EBA_CT_RE = re.compile(r"^eba_[A-Za-z0-9_]+:[A-Za-z0-9_.-]+$")
_DPM_COL_RE = re.compile(r"^[cC]\d{4}$")
_ISO4217_RE = re.compile(r"^iso4217:[A-Z]{3}$")

_NOT_APPLICABLE_VALUES = frozenset({"not applicable", "n/a", "na", "eba_qco:qx9999"})

# EU-27 + EEA + major financial jurisdictions for BRIS EUID country prefixes
_VALID_ISO3166_PREFIXES = frozenset(
    {
        "AT",
        "BE",
        "BG",
        "HR",
        "CY",
        "CZ",
        "DK",
        "EE",
        "FI",
        "FR",
        "DE",
        "GR",
        "HU",
        "IE",
        "IT",
        "LV",
        "LT",
        "LU",
        "MT",
        "NL",
        "PL",
        "PT",
        "RO",
        "SK",
        "SI",
        "ES",
        "SE",
        "IS",
        "LI",
        "NO",
        "CH",
        "GB",
        "US",
        "CA",
        "JP",
        "SG",
        "AU",
        "UA",
    }
)


def _is_valid_iso_date(value: str) -> bool:
    if not _DATE_RE.match(value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_valid_euid(value: str) -> bool:
    return bool(_EUID_RE.match(value) and value[:2] in _VALID_ISO3166_PREFIXES)


def _coerce_table(raw_table: TableInput) -> CsvTable:
    if isinstance(raw_table, CsvTable):
        return raw_table
    columns: list[str] = []
    seen: set[str] = set()
    normalized_rows: list[dict[str, str]] = []
    for row in raw_table:
        norm_row: dict[str, str] = {}
        for k, v in row.items():
            key = str(k)
            if key not in seen:
                seen.add(key)
                columns.append(key)
            norm_row[key] = "" if v is None else str(v)
        normalized_rows.append(norm_row)
    return CsvTable(columns=columns, rows=normalized_rows)


def _parse_csv_bytes(raw: bytes) -> CsvTable:
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    all_rows = list(reader)
    if not all_rows:
        return CsvTable(columns=[], rows=[])
    raw_headers = all_rows[0]
    columns: list[str] = []
    for idx, header in enumerate(raw_headers):
        col = header.strip()
        if not col:
            columns.append(f"Unnamed: {idx}")
        else:
            columns.append(col)
    rows: list[dict[str, str]] = []
    for data_row in all_rows[1:]:
        if not data_row or all(not cell.strip() for cell in data_row):
            continue
        row_dict: dict[str, str] = {}
        for idx, col_name in enumerate(columns):
            row_dict[col_name] = data_row[idx] if idx < len(data_row) else ""
        rows.append(row_dict)
    return CsvTable(columns=columns, rows=rows)


class DoraRoiValidator:
    """Stateless pre-flight validator for EU DORA Register of Information (RoI) packages."""

    def validate_tables(self, tables: Mapping[str, TableInput]) -> ValidationReport:
        """Validate a mapping of {table_name: CsvTable | list[dict]} across all 15 DORA RoI rules."""
        t0 = time.perf_counter()
        issues: list[ValidationIssue] = []
        normalized_tables: dict[str, CsvTable] = {}

        for raw_name, raw_table in tables.items():
            canon, is_legacy = normalize_template_code(raw_name)
            if canon is None:
                issues.append(
                    ValidationIssue(
                        code="UNKNOWN_TABLE",
                        severity=Severity.WARNING,
                        table=raw_name,
                        message=f"Table '{raw_name}' is not in the canonical 15-table ITS (EU) 2024/2956 set.",
                    )
                )
                continue
            if is_legacy:
                issues.append(
                    ValidationIssue(
                        code="LEGACY_DRY_RUN_TEMPLATE_CODE",
                        severity=Severity.WARNING,
                        table=canon,
                        value=raw_name,
                        message=(
                            f"Legacy ESAs Dry Run template code '{raw_name}' detected; "
                            f"use '{DORA_ROI_TABLES[canon]['oj_code']}' / '{canon}.csv' for ITS (EU) 2024/2956."
                        ),
                    )
                )
            normalized_tables[canon] = _coerce_table(raw_table)

        total_rows = sum(len(tbl) for tbl in normalized_tables.values())

        # 1. Header validation (EBA Error 801), required columns & primary key checks
        for table_name, tbl in normalized_tables.items():
            spec = DORA_ROI_TABLES[table_name]
            self._check_headers(table_name, tbl, spec, issues)
            missing_cols = [c for c in spec["required_cols"] if c not in tbl.columns]
            for col in missing_cols:
                issues.append(
                    ValidationIssue(
                        code="MISSING_REQUIRED_COLUMN",
                        severity=Severity.ERROR,
                        table=table_name,
                        column=col,
                        message=f"Mandatory column '{col}' is missing from {table_name}.",
                    )
                )
            self._check_primary_keys(table_name, tbl, spec, issues)

        # 2. Build primary key sets for relational FK checks
        entities = self._col_set(normalized_tables, "b_01.02", "c0010") | self._col_set(
            normalized_tables, "b_01.01", "c0010"
        )
        branches = self._col_set(normalized_tables, "b_01.03", "c0010")
        contracts = self._col_set(normalized_tables, "b_02.01", "c0010")
        providers = self._col_set(normalized_tables, "b_05.01", "c0010")
        functions = self._col_set(normalized_tables, "b_06.01", "c0010")

        entities_present = "b_01.02" in normalized_tables or "b_01.01" in normalized_tables
        branches_present = "b_01.03" in normalized_tables
        contracts_present = "b_02.01" in normalized_tables
        providers_present = "b_05.01" in normalized_tables
        functions_present = "b_06.01" in normalized_tables

        # 3. Complete 15-table ITS (EU) 2024/2956 relational FK graph (EBA Rule 807)
        fk_specs: list[tuple[str, str, set[str], str, bool, bool, frozenset[str]]] = [
            ("b_01.03", "c0020", entities, "ORPHAN_ENTITY_FK", entities_present, False, frozenset()),
            ("b_02.01", "c0030", contracts, "ORPHAN_CONTRACT_FK", contracts_present, True, frozenset()),
            ("b_02.02", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_02.02", "c0020", entities, "ORPHAN_ENTITY_FK", entities_present, False, frozenset()),
            ("b_02.02", "c0030", providers, "ORPHAN_PROVIDER_FK", providers_present, False, frozenset()),
            ("b_02.02", "c0050", functions, "ORPHAN_FUNCTION_FK", functions_present, True, frozenset()),
            ("b_02.03", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_02.03", "c0020", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_03.01", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_03.01", "c0020", entities, "ORPHAN_ENTITY_FK", entities_present, False, frozenset()),
            ("b_03.02", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_03.02", "c0020", providers, "ORPHAN_PROVIDER_FK", providers_present, False, frozenset()),
            ("b_03.03", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_03.03", "c0020", entities, "ORPHAN_ENTITY_FK", entities_present, False, frozenset()),
            ("b_04.01", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_04.01", "c0020", entities, "ORPHAN_ENTITY_FK", entities_present, False, frozenset()),
            ("b_04.01", "c0040", branches, "ORPHAN_BRANCH_FK", branches_present, True, _NOT_APPLICABLE_VALUES),
            ("b_05.02", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_05.02", "c0030", providers, "ORPHAN_PROVIDER_FK", providers_present, False, frozenset()),
            ("b_05.02", "c0060", providers, "ORPHAN_SUBCONTRACTOR_FK", providers_present, True, frozenset()),
            ("b_05.02", "c0080", providers, "ORPHAN_SUBCONTRACTOR_FK", providers_present, True, frozenset()),
            ("b_06.01", "c0040", entities, "ORPHAN_ENTITY_FK", entities_present, False, frozenset()),
            ("b_07.01", "c0010", contracts, "ORPHAN_CONTRACT_FK", contracts_present, False, frozenset()),
            ("b_07.01", "c0020", providers, "ORPHAN_PROVIDER_FK", providers_present, False, frozenset()),
            ("b_07.01", "c0040", entities, "ORPHAN_ENTITY_FK", entities_present, True, frozenset()),
        ]
        for tname, col, targets, err_code, p_present, allow_emp, ign_vals in fk_specs:
            self._check_fk(
                normalized_tables,
                tname,
                col,
                targets,
                err_code,
                issues,
                p_present,
                allow_empty=allow_emp,
                ignore_values=ign_vals,
            )

        # 4. Typed DPM validation & RTS (EU) 2024/1773 / 2025/532 governance checks
        for table_name, tbl in normalized_tables.items():
            self._check_table_formats(table_name, tbl, DORA_ROI_TABLES[table_name], issues)

        self._check_b0202_chronology(normalized_tables, issues)
        self._check_b0502_supply_chain(normalized_tables, issues)
        self._check_b0601_rto_rpo(normalized_tables, issues)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        error_count = sum(1 for i in issues if i.severity == Severity.ERROR)
        warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)

        return ValidationReport(
            valid=error_count == 0,
            tables_checked=sorted(normalized_tables.keys()),
            total_rows=total_rows,
            error_count=error_count,
            warning_count=warning_count,
            issues=issues,
            elapsed_ms=elapsed_ms,
        )

    def validate_zip_file(self, path: Path | str) -> ValidationReport:
        """Validate an xBRL-CSV or plain-CSV DORA RoI ZIP archive from disk."""
        return self.validate_zip_bytes(Path(path).read_bytes())

    def validate_zip_bytes(self, payload: bytes) -> ValidationReport:
        """Validate an xBRL-CSV or plain-CSV DORA RoI ZIP archive in memory."""
        t0 = time.perf_counter()
        issues: list[ValidationIssue] = []
        tables: dict[str, CsvTable] = {}

        try:
            zf = zipfile.ZipFile(io.BytesIO(payload))
        except zipfile.BadZipFile as exc:
            return ValidationReport(
                valid=False,
                error_count=1,
                issues=[
                    ValidationIssue(
                        code="INVALID_ZIP_ARCHIVE",
                        table="archive.zip",
                        message=f"Uploaded payload is not a valid ZIP archive: {exc}",
                    )
                ],
                elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            )

        with zf:
            names = set(zf.namelist())
            self._check_json_metadata(zf, names, "reportPackage.json", "META-INF/reportPackage.json", issues)
            self._check_json_metadata(zf, names, "report.json", "reports/report.json", issues)
            self._check_parameters_csv(zf, names, issues)
            reported_true, reported_false = self._check_filing_indicators(zf, names, issues)

            present_tables: set[str] = set()
            for name in sorted(names):
                if not name.lower().endswith(".csv"):
                    continue
                filename = name.rsplit("/", 1)[-1]
                canon, _ = normalize_template_code(filename)
                if canon is None:
                    continue
                if filename != f"{canon}.csv":
                    issues.append(
                        ValidationIssue(
                            code="UPPERCASE_TEMPLATE_FILENAME",
                            severity=Severity.ERROR,
                            table=canon,
                            value=filename,
                            message=f"xBRL-CSV template filename '{filename}' must be lowercase '{canon}.csv'.",
                        )
                    )
                raw = zf.read(name)
                first_line = raw.decode("utf-8-sig", errors="replace").splitlines()[0] if raw else ""
                if first_line.rstrip().endswith(","):
                    issues.append(
                        ValidationIssue(
                            code="EBA_ERROR_801_TRAILING_COMMA_HEADER",
                            severity=Severity.ERROR,
                            table=canon,
                            message=f"CSV header in {filename} ends with a trailing comma (ghost column).",
                        )
                    )
                tbl = _parse_csv_bytes(raw)
                tables[canon] = tbl
                present_tables.add(canon)
                if canon in reported_false and len(tbl) > 0:
                    issues.append(
                        ValidationIssue(
                            code="RULE_808_UNREPORTED_TABLE_HAS_DATA",
                            severity=Severity.ERROR,
                            table=canon,
                            message=(
                                f"EBA Rule 808: {DORA_ROI_TABLES[canon]['oj_code']} is marked 'false' "
                                f"in FilingIndicators.csv but {canon}.csv contains {len(tbl)} data row(s)."
                            ),
                        )
                    )

            for req_table in sorted(reported_true - present_tables):
                issues.append(
                    ValidationIssue(
                        code="REPORTED_TEMPLATE_CSV_MISSING",
                        severity=Severity.ERROR,
                        table=req_table,
                        message=(
                            f"Template {DORA_ROI_TABLES[req_table]['oj_code']} is marked 'true' "
                            f"in FilingIndicators.csv but '{req_table}.csv' is missing from archive."
                        ),
                    )
                )

        report = self.validate_tables(tables)
        combined_issues = issues + report.issues
        error_count = sum(1 for i in combined_issues if i.severity == Severity.ERROR)
        warning_count = sum(1 for i in combined_issues if i.severity == Severity.WARNING)
        return ValidationReport(
            valid=error_count == 0,
            tables_checked=report.tables_checked,
            total_rows=report.total_rows,
            error_count=error_count,
            warning_count=warning_count,
            issues=combined_issues,
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    def inspect_zip_bytes(self, payload: bytes) -> dict[str, Any]:
        """Inspect an xBRL-CSV or plain-CSV DORA RoI ZIP archive and return structural summary."""
        try:
            zf = zipfile.ZipFile(io.BytesIO(payload))
        except zipfile.BadZipFile as exc:
            return {"valid_zip": False, "error": str(exc), "tables": {}, "files": []}

        with zf:
            names = sorted(zf.namelist())
            name_set = set(names)
            tables_summary: dict[str, dict[str, Any]] = {}
            total_rows = 0
            for name in names:
                if not name.lower().endswith(".csv"):
                    continue
                filename = name.rsplit("/", 1)[-1]
                canon, is_legacy = normalize_template_code(filename)
                if canon is None:
                    continue
                tbl = _parse_csv_bytes(zf.read(name))
                total_rows += len(tbl)
                tables_summary[canon] = {
                    "oj_code": DORA_ROI_TABLES[canon]["oj_code"],
                    "filename": name,
                    "legacy_alias": is_legacy,
                    "rows": len(tbl),
                    "columns": tbl.columns,
                }

            parameters: dict[str, str] = {}
            param_match = next((n for n in names if n.endswith("parameters.csv")), None)
            if param_match is not None:
                for row in csv.reader(io.StringIO(zf.read(param_match).decode("utf-8-sig", errors="replace"))):
                    if len(row) >= 2 and row[0].strip() != "name":
                        parameters[row[0].strip()] = row[1].strip()

            return {
                "valid_zip": True,
                "file_count": len(names),
                "has_report_package_json": any(n.endswith("reportPackage.json") for n in name_set),
                "has_report_json": any(n.endswith("report.json") for n in name_set),
                "has_parameters_csv": param_match is not None,
                "has_filing_indicators_csv": any(n.endswith("FilingIndicators.csv") for n in name_set),
                "parameters": parameters,
                "table_count": len(tables_summary),
                "total_rows": total_rows,
                "tables": tables_summary,
            }

    @staticmethod
    def _check_json_metadata(
        zf: zipfile.ZipFile,
        names: set[str],
        suffix: str,
        display_path: str,
        issues: list[ValidationIssue],
    ) -> None:
        match = next((n for n in names if n.endswith(suffix)), None)
        if match is None:
            issues.append(
                ValidationIssue(
                    code=f"MISSING_{suffix.replace('.', '_').upper()}",
                    severity=Severity.WARNING,
                    table=display_path,
                    message=f"xBRL-CSV package is missing {display_path}.",
                )
            )
            return
        try:
            data = json.loads(zf.read(match).decode("utf-8"))
            if not isinstance(data, dict) or "documentInfo" not in data:
                issues.append(
                    ValidationIssue(
                        code=f"INVALID_{suffix.replace('.', '_').upper()}",
                        severity=Severity.ERROR,
                        table=display_path,
                        message=f"{display_path} is missing required 'documentInfo' root key.",
                    )
                )
        except Exception as exc:
            issues.append(
                ValidationIssue(
                    code=f"MALFORMED_{suffix.replace('.', '_').upper()}",
                    severity=Severity.ERROR,
                    table=display_path,
                    message=f"Failed to parse {display_path}: {exc}",
                )
            )

    @staticmethod
    def _check_parameters_csv(zf: zipfile.ZipFile, names: set[str], issues: list[ValidationIssue]) -> None:
        match = next((n for n in names if n.endswith("parameters.csv")), None)
        if match is None:
            return
        rows = list(csv.reader(io.StringIO(zf.read(match).decode("utf-8-sig", errors="replace"))))
        if not rows or [c.strip() for c in rows[0]] != ["name", "value"]:
            issues.append(
                ValidationIssue(
                    code="RULE_723_INVALID_PARAMETERS_HEADER",
                    severity=Severity.ERROR,
                    table="reports/parameters.csv",
                    row_index=0,
                    message="EBA Rule 723: parameters.csv header must strictly be 'name,value'.",
                )
            )
            return
        seen_params: set[str] = set()
        for idx, row in enumerate(rows[1:], start=1):
            if len(row) < 2:
                continue
            pname, pval = row[0].strip(), row[1].strip()
            seen_params.add(pname)
            if pname == "refPeriod" and not _is_valid_iso_date(pval):
                issues.append(
                    ValidationIssue(
                        code="INVALID_DATE_FORMAT",
                        severity=Severity.ERROR,
                        table="reports/parameters.csv",
                        row_index=idx,
                        column="refPeriod",
                        value=pval,
                        message=f"Invalid refPeriod '{pval}' in parameters.csv (expected YYYY-MM-DD).",
                    )
                )
            elif pname == "entityID":
                lei_val = pval.split(":", 1)[-1]
                if len(lei_val) == 20 and not validate_lei_checksum(lei_val):
                    issues.append(
                        ValidationIssue(
                            code="INVALID_LEI_CHECKSUM",
                            severity=Severity.ERROR,
                            table="reports/parameters.csv",
                            row_index=idx,
                            column="entityID",
                            value=pval,
                            message=f"Invalid ISO 17442 LEI '{lei_val}' in parameters.csv entityID.",
                        )
                    )
            elif pname == "baseCurrency" and not _ISO4217_RE.match(pval):
                issues.append(
                    ValidationIssue(
                        code="INVALID_BASE_CURRENCY_FORMAT",
                        severity=Severity.ERROR,
                        table="reports/parameters.csv",
                        row_index=idx,
                        column="baseCurrency",
                        value=pval,
                        message=f"Invalid baseCurrency '{pval}' in parameters.csv (expected 'iso4217:XXX').",
                    )
                )

        for req_param in ("entityID", "refPeriod", "baseCurrency"):
            if req_param not in seen_params:
                issues.append(
                    ValidationIssue(
                        code="RULE_723_MISSING_PARAMETER",
                        severity=Severity.ERROR,
                        table="reports/parameters.csv",
                        column=req_param,
                        message=f"EBA Rule 723: parameters.csv is missing mandatory parameter '{req_param}'.",
                    )
                )

    @staticmethod
    def _check_filing_indicators(
        zf: zipfile.ZipFile, names: set[str], issues: list[ValidationIssue]
    ) -> tuple[set[str], set[str]]:
        match = next((n for n in names if n.endswith("FilingIndicators.csv")), None)
        if match is None:
            legacy_match = next((n for n in names if n.endswith("FilingIndicator.csv")), None)
            if legacy_match is None:
                issues.append(
                    ValidationIssue(
                        code="MISSING_FILING_INDICATORS",
                        severity=Severity.WARNING,
                        table="reports/FilingIndicators.csv",
                        message="xBRL-CSV package is missing reports/FilingIndicators.csv.",
                    )
                )
                return set(), set()
            match = legacy_match
            issues.append(
                ValidationIssue(
                    code="LEGACY_SINGULAR_FILING_INDICATOR",
                    severity=Severity.WARNING,
                    table="reports/FilingIndicator.csv",
                    message="Use plural 'reports/FilingIndicators.csv' per EBA Taxonomy 4.0.",
                )
            )

        rows = list(csv.reader(io.StringIO(zf.read(match).decode("utf-8-sig", errors="replace"))))
        if not rows or [c.strip() for c in rows[0]] != ["templateID", "reported"]:
            issues.append(
                ValidationIssue(
                    code="INVALID_FILING_INDICATORS_HEADER",
                    severity=Severity.ERROR,
                    table="reports/FilingIndicators.csv",
                    row_index=0,
                    message="FilingIndicators.csv header must be 'templateID,reported'.",
                )
            )
            return set(), set()

        declared_oj: set[str] = set()
        reported_true: set[str] = set()
        reported_false: set[str] = set()
        for idx, row in enumerate(rows[1:], start=1):
            if len(row) < 2:
                continue
            tid, rep = row[0].strip(), row[1].strip().lower()
            if rep not in {"true", "false"}:
                issues.append(
                    ValidationIssue(
                        code="RULE_808_INVALID_BOOLEAN",
                        severity=Severity.ERROR,
                        table="reports/FilingIndicators.csv",
                        row_index=idx,
                        column="reported",
                        value=row[1].strip(),
                        message=f"EBA Rule 808: reported value '{row[1].strip()}' must be 'true' or 'false'.",
                    )
                )
            canon, _ = normalize_template_code(tid)
            if canon is not None:
                declared_oj.add(DORA_ROI_TABLES[canon]["oj_code"])
                if rep == "true":
                    reported_true.add(canon)
                elif rep == "false":
                    reported_false.add(canon)

        missing_templates = [code for code in CANONICAL_OJ_TEMPLATE_CODES if code not in declared_oj]
        if missing_templates:
            issues.append(
                ValidationIssue(
                    code="RULE_808_INCOMPLETE_FILING_INDICATORS",
                    severity=Severity.ERROR,
                    table="reports/FilingIndicators.csv",
                    value=",".join(missing_templates),
                    message=(
                        "EBA Rule 808: FilingIndicators.csv must declare all 15 templates "
                        f"(B_01.01..B_99.01); missing: {', '.join(missing_templates)}."
                    ),
                )
            )
        return reported_true, reported_false

    @staticmethod
    def _check_headers(
        table_name: str,
        tbl: CsvTable,
        spec: TableSpec,
        issues: list[ValidationIssue],
    ) -> None:
        valid_cols = set(spec["all_dpm_cols"])
        for col_str in tbl.columns:
            if not col_str.strip() or col_str.startswith("Unnamed:"):
                issues.append(
                    ValidationIssue(
                        code="EBA_ERROR_801_TRAILING_COMMA_HEADER",
                        severity=Severity.ERROR,
                        table=table_name,
                        column=col_str,
                        message=f"Empty or unnamed ghost column '{col_str}' detected in {table_name}.",
                    )
                )
            elif table_name == "b_03.03" and col_str.lower() == "c0030":
                issues.append(
                    ValidationIssue(
                        code="EBA_ERROR_801_B0303_C0031_REQUIRED",
                        severity=Severity.ERROR,
                        table=table_name,
                        column=col_str,
                        message="EBA DPM 4.0 exception: B_03.03 must use 'c0031' instead of 'c0030'.",
                    )
                )
            elif col_str != col_str.lower() and _DPM_COL_RE.match(col_str):
                issues.append(
                    ValidationIssue(
                        code="EBA_ERROR_801_INVALID_COLUMN",
                        severity=Severity.ERROR,
                        table=table_name,
                        column=col_str,
                        message=f"EBA Error 801: column '{col_str}' in {table_name} must be lowercase.",
                    )
                )
            elif _DPM_COL_RE.match(col_str) and col_str not in valid_cols:
                issues.append(
                    ValidationIssue(
                        code="EBA_ERROR_801_INVALID_COLUMN",
                        severity=Severity.ERROR,
                        table=table_name,
                        column=col_str,
                        message=f"EBA Error 801: column '{col_str}' is not defined for {table_name}.",
                    )
                )

    @staticmethod
    def _check_primary_keys(
        table_name: str,
        tbl: CsvTable,
        spec: TableSpec,
        issues: list[ValidationIssue],
    ) -> None:
        pk_col = spec["pk"]
        if pk_col is None or pk_col not in tbl.columns or len(tbl) == 0:
            return
        seen: set[tuple[str, ...]] = set()
        has_head_office = table_name == "b_01.03" and "c0020" in tbl.columns
        for idx, row in enumerate(tbl.rows):
            pk_val = row.get(pk_col, "").strip()
            if not pk_val:
                issues.append(
                    ValidationIssue(
                        code="EMPTY_PRIMARY_KEY",
                        severity=Severity.ERROR,
                        table=table_name,
                        row_index=idx,
                        column=pk_col,
                        message=f"Empty primary key in {table_name}.{pk_col} at row {idx}.",
                    )
                )
                continue
            key = (pk_val, row.get("c0020", "").strip()) if has_head_office else (pk_val,)
            if key in seen:
                issues.append(
                    ValidationIssue(
                        code="DUPLICATE_PRIMARY_KEY",
                        severity=Severity.ERROR,
                        table=table_name,
                        row_index=idx,
                        column=pk_col,
                        value=pk_val,
                        message=f"Duplicate primary key '{pk_val}' in {table_name}.{pk_col} at row {idx}.",
                    )
                )
            else:
                seen.add(key)

    @staticmethod
    def _col_set(tables: dict[str, CsvTable], table_name: str, col: str) -> set[str]:
        tbl = tables.get(table_name)
        if tbl is None or col not in tbl.columns:
            return set()
        return {v.strip() for v in tbl.col_values(col) if v.strip()}

    @staticmethod
    def _check_fk(
        tables: dict[str, CsvTable],
        table_name: str,
        col: str,
        valid_targets: set[str],
        code: str,
        issues: list[ValidationIssue],
        parent_present: bool,
        *,
        allow_empty: bool = False,
        ignore_values: frozenset[str] = frozenset(),
    ) -> None:
        tbl = tables.get(table_name)
        if tbl is None or col not in tbl.columns:
            return
        for idx, val in enumerate(tbl.col_values(col)):
            s = val.strip()
            if not s:
                if not allow_empty:
                    issues.append(
                        ValidationIssue(
                            code="EMPTY_MANDATORY_FK",
                            severity=Severity.ERROR,
                            table=table_name,
                            row_index=idx,
                            column=col,
                            message=f"Empty mandatory foreign key in {table_name}.{col} at row {idx}.",
                        )
                    )
                continue
            if s.lower() in ignore_values:
                continue
            if (parent_present or valid_targets) and s not in valid_targets:
                issues.append(
                    ValidationIssue(
                        code=code,
                        severity=Severity.ERROR,
                        table=table_name,
                        row_index=idx,
                        column=col,
                        value=s,
                        message=f"Orphan foreign key '{s}' in {table_name}.{col} (row {idx}) has no parent record.",
                    )
                )

    @staticmethod
    def _is_lei_type(type_val: str) -> bool:
        t = type_val.strip().lower()
        return t == "lei" or t.endswith(":qx2000") or t.endswith(":x21")

    @staticmethod
    def _is_euid_type(type_val: str) -> bool:
        t = type_val.strip().lower()
        return t == "euid" or t.endswith(":qx2001")

    @classmethod
    def _check_table_formats(
        cls,
        table_name: str,
        tbl: CsvTable,
        spec: TableSpec,
        issues: list[ValidationIssue],
    ) -> None:
        lei_cols = set(spec["lei_cols"])
        date_cols = set(spec["date_cols"])
        id_pair_map = dict(spec["id_type_pairs"])

        for col_str in tbl.columns:
            col_lower = col_str.lower()
            values = tbl.col_values(col_str)
            type_col = id_pair_map.get(col_str)
            type_values = tbl.col_values(type_col) if type_col and type_col in tbl.columns else None

            for idx, raw in enumerate(values):
                s = raw.strip()
                if not s:
                    continue

                if table_name == "b_99.01" and ("\n" in s or "\r" in s):
                    issues.append(
                        ValidationIssue(
                            code="MULTILINE_CELL_FORBIDDEN",
                            severity=Severity.ERROR,
                            table=table_name,
                            row_index=idx,
                            column=col_str,
                            message=(
                                f"Line break detected in {table_name}.{col_str} row {idx}; "
                                "b_99.01 cells must be single-line."
                            ),
                        )
                    )

                is_lei_col = col_str in lei_cols or "lei" in col_lower
                is_date_col = col_str in date_cols or "date" in col_lower
                is_euid_col = "euid" in col_lower

                if type_values is not None:
                    tval = type_values[idx]
                    if cls._is_lei_type(tval):
                        is_lei_col = True
                    elif cls._is_euid_type(tval):
                        is_euid_col = True

                if is_lei_col and not validate_lei_checksum(s):
                    issues.append(
                        ValidationIssue(
                            code="INVALID_LEI_CHECKSUM",
                            severity=Severity.ERROR,
                            table=table_name,
                            row_index=idx,
                            column=col_str,
                            value=s,
                            message=f"Invalid ISO 17442 LEI '{s}' in {table_name}.{col_str} at row {idx}.",
                        )
                    )
                elif is_euid_col and not _is_valid_euid(s):
                    issues.append(
                        ValidationIssue(
                            code="INVALID_EUID_FORMAT",
                            severity=Severity.ERROR,
                            table=table_name,
                            row_index=idx,
                            column=col_str,
                            value=s,
                            message=(
                                f"Invalid BRIS EUID '{s}' in {table_name}.{col_str} "
                                "(must start with valid 2-letter ISO 3166-1 country prefix)."
                            ),
                        )
                    )
                elif is_date_col and not _is_valid_iso_date(s):
                    issues.append(
                        ValidationIssue(
                            code="INVALID_DATE_FORMAT",
                            severity=Severity.ERROR,
                            table=table_name,
                            row_index=idx,
                            column=col_str,
                            value=s,
                            message=f"Invalid date '{s}' in {table_name}.{col_str} (expected ISO YYYY-MM-DD).",
                        )
                    )
                elif s.startswith("eba_") and not _EBA_CT_RE.match(s):
                    issues.append(
                        ValidationIssue(
                            code="INVALID_EBA_DPM_CODE",
                            severity=Severity.ERROR,
                            table=table_name,
                            row_index=idx,
                            column=col_str,
                            value=s,
                            message=f"Malformed EBA DPM code '{s}' in {table_name}.{col_str}.",
                        )
                    )

    @staticmethod
    def _check_b0202_chronology(tables: dict[str, CsvTable], issues: list[ValidationIssue]) -> None:
        tbl = tables.get("b_02.02")
        if tbl is None or "c0070" not in tbl.columns or "c0080" not in tbl.columns:
            return
        for idx, row in enumerate(tbl.rows):
            start_s = row.get("c0070", "").strip()
            end_s = row.get("c0080", "").strip()
            if _is_valid_iso_date(start_s) and _is_valid_iso_date(end_s) and end_s < start_s:
                issues.append(
                    ValidationIssue(
                        code="CONTRACT_END_BEFORE_START",
                        severity=Severity.ERROR,
                        table="b_02.02",
                        row_index=idx,
                        column="c0080",
                        value=end_s,
                        message=f"Contract end date '{end_s}' precedes start date '{start_s}' in b_02.02 row {idx}.",
                    )
                )

    @staticmethod
    def _check_b0502_supply_chain(tables: dict[str, CsvTable], issues: list[ValidationIssue]) -> None:
        tbl = tables.get("b_05.02")
        if tbl is None or "c0050" not in tbl.columns:
            return
        has_sub_col = "c0060" in tbl.columns
        for idx, row in enumerate(tbl.rows):
            rank_s = row.get("c0050", "").strip()
            if not rank_s:
                continue
            try:
                rank = int(rank_s)
            except ValueError:
                rank = 0
            if rank < 1:
                issues.append(
                    ValidationIssue(
                        code="INVALID_SUPPLY_CHAIN_RANK",
                        severity=Severity.ERROR,
                        table="b_05.02",
                        row_index=idx,
                        column="c0050",
                        value=rank_s,
                        message=f"Supply chain rank '{rank_s}' in b_05.02.c0050 row {idx} must be an integer >= 1.",
                    )
                )
            elif rank >= 2 and (not has_sub_col or not row.get("c0060", "").strip()):
                issues.append(
                    ValidationIssue(
                        code="MISSING_SUBCONTRACTOR_LINK_FOR_RANK",
                        severity=Severity.ERROR,
                        table="b_05.02",
                        row_index=idx,
                        column="c0060",
                        message=f"Supply chain rank {rank} in b_05.02 row {idx} requires subcontractor ID in c0060.",
                    )
                )

    @staticmethod
    def _check_b0601_rto_rpo(tables: dict[str, CsvTable], issues: list[ValidationIssue]) -> None:
        tbl = tables.get("b_06.01")
        if tbl is None:
            return
        for col in ("c0080", "c0090"):
            if col not in tbl.columns:
                continue
            for idx, raw in enumerate(tbl.col_values(col)):
                s = raw.strip()
                if not s:
                    continue
                try:
                    val = int(s)
                except ValueError:
                    val = -1
                if val < 0:
                    issues.append(
                        ValidationIssue(
                            code="INVALID_RTO_RPO_HOURS",
                            severity=Severity.ERROR,
                            table="b_06.01",
                            row_index=idx,
                            column=col,
                            value=s,
                            message=f"RTO/RPO value '{s}' in b_06.01.{col} row {idx} must be a non-negative integer.",
                        )
                    )


def validate_dora_roi_foreign_keys(b02_contracts: set[str], b05_subcontractors: list[dict[str, Any]]) -> list[str]:
    """Minimalist helper for quick contract FK and LEI checks."""
    errors: list[str] = []
    for row in b05_subcontractors:
        if row.get("contract_ref") not in b02_contracts:
            errors.append(f"ORPHAN_CONTRACT_FK:{row.get('contract_ref')}")
        lei = str(row.get("lei", ""))
        if not validate_lei_checksum(lei):
            errors.append(f"INVALID_LEI_FORMAT:{lei}")
    return errors
