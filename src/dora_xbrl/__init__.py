"""EU DORA Register of Information (RoI) xBRL-CSV & LEI/DPM Pre-Flight Gate."""

from .lei import GleifClient, batch_find_invalid_leis, validate_lei_checksum
from .license_guard import LicenseStatus, check_license, require_pro_license
from .models import (
    CANONICAL_OJ_TEMPLATE_CODES,
    DORA_ROI_RULES,
    DORA_ROI_TABLES,
    CsvTable,
    LeiCheckResult,
    RuleSpec,
    Severity,
    ValidationIssue,
    ValidationReport,
    normalize_template_code,
)
from .storage import LicenseVault
from .validator import DoraRoiValidator, validate_dora_roi_foreign_keys

__all__ = [
    "CANONICAL_OJ_TEMPLATE_CODES",
    "DORA_ROI_RULES",
    "DORA_ROI_TABLES",
    "CsvTable",
    "DoraRoiValidator",
    "GleifClient",
    "LeiCheckResult",
    "LicenseStatus",
    "LicenseVault",
    "RuleSpec",
    "Severity",
    "ValidationIssue",
    "ValidationReport",
    "batch_find_invalid_leis",
    "check_license",
    "normalize_template_code",
    "require_pro_license",
    "validate_dora_roi_foreign_keys",
    "validate_lei_checksum",
]

__version__ = "1.0.1"
