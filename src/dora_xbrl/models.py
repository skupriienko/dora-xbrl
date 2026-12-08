"""Data models and ITS (EU) 2024/2956 15-table DORA RoI schema definitions (EBA DPM 4.0)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any, TypedDict


class Severity(StrEnum):
    """Validation issue severity."""

    ERROR = "ERROR"
    WARNING = "WARNING"


@dataclass(slots=True)
class ValidationIssue:
    """A single deterministic validation finding."""

    code: str
    table: str
    message: str
    severity: Severity = Severity.ERROR
    row_index: int | None = None
    column: str | None = None
    value: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize issue to a JSON-compatible dictionary."""
        data = asdict(self)
        data["severity"] = self.severity.value
        return data


@dataclass(slots=True)
class LeiCheckResult:
    """Result of ISO 17442 checksum and optional GLEIF API lookup."""

    lei: str
    checksum_valid: bool
    gleif_status: str | None = None
    entity_name: str | None = None
    cached: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize LEI check result to a JSON-compatible dictionary."""
        return asdict(self)

    def to_json(self, indent: int | None = 2) -> str:
        """Serialize LEI check result to JSON."""
        return json.dumps(self.to_dict(), indent=indent)


@dataclass(slots=True)
class ValidationReport:
    """Complete pre-flight validation report for a DORA RoI submission."""

    valid: bool
    tables_checked: list[str] = field(default_factory=list)
    total_rows: int = 0
    error_count: int = 0
    warning_count: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)
    elapsed_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation report to a JSON-compatible dictionary."""
        return {
            "valid": self.valid,
            "tables_checked": list(self.tables_checked),
            "total_rows": self.total_rows,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "issues": [issue.to_dict() for issue in self.issues],
            "elapsed_ms": self.elapsed_ms,
        }

    def to_json(self, indent: int | None = 2) -> str:
        """Serialize validation report to JSON."""
        return json.dumps(self.to_dict(), indent=indent)

    def model_dump_json(self, indent: int | None = 2) -> str:
        """Compatibility alias for JSON serialization."""
        return self.to_json(indent=indent)


@dataclass(slots=True)
class CsvTable:
    """Lightweight stdlib representation of a parsed CSV table."""

    columns: list[str]
    rows: list[dict[str, str]] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.rows)

    def col_values(self, col: str) -> list[str]:
        """Return all cell values for a column in row order."""
        if col not in self.columns:
            return []
        return [row.get(col, "") for row in self.rows]


class TableSpec(TypedDict):
    """Schema specification for one ITS (EU) 2024/2956 DORA RoI template."""

    oj_code: str
    csv_filename: str
    dry_run_alias: str
    name: str
    pk: str | None
    required_cols: list[str]
    all_dpm_cols: list[str]
    lei_cols: list[str]
    id_type_pairs: list[tuple[str, str]]
    date_cols: list[str]


class RuleSpec(TypedDict):
    """Metadata for a deterministic DORA RoI validation rule."""

    code: str
    eba_ref: str
    severity: str
    scope: str
    description: str


def _cols_range(start: int, end: int, exclude: set[int] | None = None) -> list[str]:
    skip = exclude or set()
    return [f"c{n:04d}" for n in range(start, end + 1, 10) if n not in skip]


# Canonical 15-table DORA RoI specification under Commission Implementing Regulation (EU) 2024/2956
# aligned with EBA Reporting Framework 4.0 (xBRL-CSV).
DORA_ROI_TABLES: dict[str, TableSpec] = {
    "b_01.01": {
        "oj_code": "B_01.01",
        "csv_filename": "b_01.01.csv",
        "dry_run_alias": "RT.01.01",
        "name": "Entity maintaining the register of information",
        "pk": "c0010",
        "required_cols": ["c0010", "c0020", "c0030", "c0040", "c0050", "c0060"],
        "all_dpm_cols": _cols_range(10, 60),
        "lei_cols": ["c0010"],
        "id_type_pairs": [],
        "date_cols": ["c0060"],
    },
    "b_01.02": {
        "oj_code": "B_01.02",
        "csv_filename": "b_01.02.csv",
        "dry_run_alias": "RT.01.02",
        "name": "Entities within the scope of consolidation",
        "pk": "c0010",
        "required_cols": ["c0010", "c0020", "c0030", "c0040"],
        "all_dpm_cols": _cols_range(10, 110),
        "lei_cols": ["c0010", "c0060"],
        "id_type_pairs": [],
        "date_cols": ["c0070", "c0080", "c0090"],
    },
    "b_01.03": {
        "oj_code": "B_01.03",
        "csv_filename": "b_01.03.csv",
        "dry_run_alias": "RT.01.03",
        "name": "List of branches",
        "pk": "c0010",
        "required_cols": ["c0010", "c0020", "c0030", "c0040"],
        "all_dpm_cols": _cols_range(10, 40),
        "lei_cols": ["c0020"],
        "id_type_pairs": [],
        "date_cols": [],
    },
    "b_02.01": {
        "oj_code": "B_02.01",
        "csv_filename": "b_02.01.csv",
        "dry_run_alias": "RT.02.01",
        "name": "Contractual arrangements - General information",
        "pk": "c0010",
        "required_cols": ["c0010", "c0020", "c0040"],
        "all_dpm_cols": _cols_range(10, 50),
        "lei_cols": [],
        "id_type_pairs": [],
        "date_cols": [],
    },
    "b_02.02": {
        "oj_code": "B_02.02",
        "csv_filename": "b_02.02.csv",
        "dry_run_alias": "RT.02.02",
        "name": "Contractual arrangements - Specific information",
        "pk": None,
        "required_cols": ["c0010", "c0020", "c0030", "c0040", "c0050", "c0060", "c0070"],
        "all_dpm_cols": _cols_range(10, 180),
        "lei_cols": ["c0020"],
        "id_type_pairs": [("c0030", "c0040")],
        "date_cols": ["c0070", "c0080"],
    },
    "b_02.03": {
        "oj_code": "B_02.03",
        "csv_filename": "b_02.03.csv",
        "dry_run_alias": "RT.02.03",
        "name": "List of intra-group contractual arrangements",
        "pk": None,
        "required_cols": ["c0010", "c0020"],
        "all_dpm_cols": _cols_range(10, 30),
        "lei_cols": [],
        "id_type_pairs": [],
        "date_cols": [],
    },
    "b_03.01": {
        "oj_code": "B_03.01",
        "csv_filename": "b_03.01.csv",
        "dry_run_alias": "RT.03.01",
        "name": "Entities signing contractual arrangements for receiving ICT services",
        "pk": None,
        "required_cols": ["c0010", "c0020"],
        "all_dpm_cols": _cols_range(10, 30),
        "lei_cols": ["c0020"],
        "id_type_pairs": [],
        "date_cols": [],
    },
    "b_03.02": {
        "oj_code": "B_03.02",
        "csv_filename": "b_03.02.csv",
        "dry_run_alias": "RT.03.02",
        "name": "ICT third-party service providers signing contractual arrangements",
        "pk": None,
        "required_cols": ["c0010", "c0020"],
        "all_dpm_cols": _cols_range(10, 30),
        "lei_cols": [],
        "id_type_pairs": [("c0020", "c0030")],
        "date_cols": [],
    },
    "b_03.03": {
        "oj_code": "B_03.03",
        "csv_filename": "b_03.03.csv",
        "dry_run_alias": "RT.03.03",
        "name": "Entities signing intra-group contractual arrangements (providing side)",
        "pk": None,
        "required_cols": ["c0010", "c0020"],
        # Official EBA DPM 4.0 exception: technical column is c0031 (not c0030)
        "all_dpm_cols": ["c0010", "c0020", "c0031"],
        "lei_cols": ["c0020"],
        "id_type_pairs": [],
        "date_cols": [],
    },
    "b_04.01": {
        "oj_code": "B_04.01",
        "csv_filename": "b_04.01.csv",
        "dry_run_alias": "RT.04.01",
        "name": "Entities making use of the ICT services",
        "pk": None,
        "required_cols": ["c0010", "c0020", "c0030"],
        "all_dpm_cols": _cols_range(10, 40),
        "lei_cols": ["c0020"],
        "id_type_pairs": [],
        "date_cols": [],
    },
    "b_05.01": {
        "oj_code": "B_05.01",
        "csv_filename": "b_05.01.csv",
        "dry_run_alias": "RT.05.01",
        "name": "ICT third-party service providers",
        "pk": "c0010",
        "required_cols": ["c0010", "c0020", "c0050"],
        "all_dpm_cols": _cols_range(10, 140),
        "lei_cols": [],
        "id_type_pairs": [("c0010", "c0020"), ("c0030", "c0040")],
        "date_cols": [],
    },
    "b_05.02": {
        "oj_code": "B_05.02",
        "csv_filename": "b_05.02.csv",
        "dry_run_alias": "RT.05.02",
        "name": "ICT service supply chain (subcontractors)",
        "pk": None,
        "required_cols": ["c0010", "c0020", "c0030", "c0040", "c0050"],
        "all_dpm_cols": _cols_range(10, 110),
        "lei_cols": [],
        "id_type_pairs": [("c0030", "c0040"), ("c0060", "c0070"), ("c0080", "c0090")],
        "date_cols": [],
    },
    "b_06.01": {
        "oj_code": "B_06.01",
        "csv_filename": "b_06.01.csv",
        "dry_run_alias": "RT.06.01",
        "name": "Functions identification",
        "pk": "c0010",
        "required_cols": ["c0010", "c0020", "c0030", "c0040"],
        "all_dpm_cols": _cols_range(10, 100),
        "lei_cols": ["c0040"],
        "id_type_pairs": [],
        "date_cols": ["c0070"],
    },
    "b_07.01": {
        "oj_code": "B_07.01",
        "csv_filename": "b_07.01.csv",
        "dry_run_alias": "RT.07.01",
        "name": "Assessments of the ICT services",
        "pk": None,
        "required_cols": ["c0010", "c0020", "c0030", "c0040"],
        "all_dpm_cols": _cols_range(10, 120),
        "lei_cols": ["c0040"],
        "id_type_pairs": [("c0020", "c0030")],
        "date_cols": ["c0070", "c0080"],
    },
    "b_99.01": {
        "oj_code": "B_99.01",
        "csv_filename": "b_99.01.csv",
        "dry_run_alias": "RT.99.01",
        "name": "Definitions from entities making use of the ICT services",
        "pk": None,
        "required_cols": ["c0010"],
        "all_dpm_cols": _cols_range(10, 190),
        "lei_cols": [],
        "id_type_pairs": [],
        "date_cols": [],
    },
}

CANONICAL_OJ_TEMPLATE_CODES: list[str] = [spec["oj_code"] for spec in DORA_ROI_TABLES.values()]

DORA_ROI_RULES: list[RuleSpec] = [
    {
        "code": "EBA_ERROR_801_TRAILING_COMMA_HEADER",
        "eba_ref": "EBA Error 801",
        "severity": "ERROR",
        "scope": "CSV Header",
        "description": "CSV header must not end with a trailing comma or contain unnamed ghost columns.",
    },
    {
        "code": "EBA_ERROR_801_B0303_C0031_REQUIRED",
        "eba_ref": "EBA DPM 4.0",
        "severity": "ERROR",
        "scope": "b_03.03",
        "description": "Template B_03.03 must use technical column c0031 instead of c0030.",
    },
    {
        "code": "RULE_723_INVALID_PARAMETERS_HEADER",
        "eba_ref": "EBA Rule 723",
        "severity": "ERROR",
        "scope": "reports/parameters.csv",
        "description": (
            "OEF parameters.csv header must strictly be 'name,value' with entityID, refPeriod, baseCurrency."
        ),
    },
    {
        "code": "RULE_808_UNREPORTED_TABLE_HAS_DATA",
        "eba_ref": "EBA Rule 808",
        "severity": "ERROR",
        "scope": "reports/FilingIndicators.csv",
        "description": "Templates marked reported=false must not contain data rows; all 15 templates must be declared.",
    },
    {
        "code": "ORPHAN_ENTITY_FK",
        "eba_ref": "EBA Rule 807",
        "severity": "ERROR",
        "scope": "B_01..B_07",
        "description": "Every entity reference must resolve to B_01.01 or B_01.02 primary key c0010.",
    },
    {
        "code": "ORPHAN_CONTRACT_FK",
        "eba_ref": "EBA Rule 807",
        "severity": "ERROR",
        "scope": "B_02..B_07",
        "description": "Every contractual arrangement reference must resolve to B_02.01.c0010.",
    },
    {
        "code": "ORPHAN_PROVIDER_FK",
        "eba_ref": "EBA Rule 807",
        "severity": "ERROR",
        "scope": "B_02.02, B_03.02, B_05.02, B_07.01",
        "description": "Every ICT third-party service provider reference must resolve to B_05.01.c0010.",
    },
    {
        "code": "ORPHAN_FUNCTION_FK",
        "eba_ref": "EBA Rule 807",
        "severity": "ERROR",
        "scope": "B_02.02",
        "description": "Every function reference in B_02.02.c0050 must resolve to B_06.01.c0010.",
    },
    {
        "code": "INVALID_LEI_CHECKSUM",
        "eba_ref": "ISO 17442",
        "severity": "ERROR",
        "scope": "LEI Columns",
        "description": "20-character Legal Entity Identifier must satisfy ISO 17442 mod-97-10 checksum == 1.",
    },
    {
        "code": "INVALID_EUID_FORMAT",
        "eba_ref": "BRIS EUID",
        "severity": "ERROR",
        "scope": "EUID Columns",
        "description": "BRIS EUID must start with a valid 2-letter ISO 3166-1 country prefix.",
    },
    {
        "code": "CONTRACT_END_BEFORE_START",
        "eba_ref": "ITS (EU) 2024/2956",
        "severity": "ERROR",
        "scope": "b_02.02",
        "description": "Contract end date (c0080) must not precede start date (c0070).",
    },
    {
        "code": "MISSING_SUBCONTRACTOR_LINK_FOR_RANK",
        "eba_ref": "RTS (EU) 2025/532",
        "severity": "ERROR",
        "scope": "b_05.02",
        "description": "Supply chain rank >= 2 requires a subcontractor identifier in b_05.02.c0060.",
    },
    {
        "code": "INVALID_RTO_RPO_HOURS",
        "eba_ref": "ITS (EU) 2024/2956",
        "severity": "ERROR",
        "scope": "b_06.01",
        "description": "RTO (c0080) and RPO (c0090) values must be non-negative integers.",
    },
]

_TEMPLATE_CODE_RE = re.compile(r"^(?:(b|B)_|(?:rt|RT)[._])(\d{2}\.\d{2})$")


def normalize_template_code(raw: str) -> tuple[str | None, bool]:
    """Normalize a DORA RoI template code (B_01.01, b_01.01, or RT.01.01) to canonical lowercase.

    Returns (canonical_key, is_legacy_dry_run_alias). Returns (None, False) if unknown.
    """
    cleaned = raw.strip()
    if cleaned.lower().endswith(".csv"):
        cleaned = cleaned[:-4]
    m = _TEMPLATE_CODE_RE.match(cleaned)
    if not m:
        return None, False
    prefix_group = m.group(1)
    suffix = m.group(2)
    canonical = f"b_{suffix}"
    if canonical not in DORA_ROI_TABLES:
        return None, False
    is_legacy = prefix_group is None
    return canonical, is_legacy
