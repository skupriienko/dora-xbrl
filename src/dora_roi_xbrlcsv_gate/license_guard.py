"""Dual-contour license guard for dora-roi-xbrlcsv-gate (Apache-2.0 / Commercial)."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .storage import LicenseVault

DEFAULT_KEY_PREFIX = "dora_live_"
ENV_LICENSE_KEY = "DORA_GATE_LICENSE_KEY"
ENV_ENFORCE_LICENSE = "DORA_GATE_ENFORCE_LICENSE"


@dataclass(slots=True)
class LicenseStatus:
    """Evaluated license status for the current execution environment."""

    tier: str
    valid: bool
    enforced: bool
    source: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize license status to a JSON-compatible dictionary."""
        return asdict(self)


def verify_signed_token(token: str, secret: str) -> bool:
    """Verify an HMAC-SHA256 signed commercial token in format `<payload>.<hex_sig>`."""
    if "." not in token:
        return False
    payload, sig = token.rsplit(".", 1)
    if not payload or not sig:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig.lower(), expected.lower())


def check_license(
    token: str | None = None,
    *,
    vault_path: Path | None = None,
    signing_secret: str | None = None,
    enforce: bool | None = None,
) -> LicenseStatus:
    """Evaluate whether commercial license enforcement is active and satisfied."""
    is_enforced = enforce if enforce is not None else (os.environ.get(ENV_ENFORCE_LICENSE, "0") == "1")
    candidate = token if token is not None else os.environ.get(ENV_LICENSE_KEY, "").strip()

    if not is_enforced:
        return LicenseStatus(
            tier="community_apache2",
            valid=True,
            enforced=False,
            source="open_core_default",
            reason="Apache-2.0 community/under-200-employee tier active.",
        )

    if not candidate:
        return LicenseStatus(
            tier="commercial_required",
            valid=False,
            enforced=True,
            source="missing_token",
            reason=f"Commercial license enforcement active; set {ENV_LICENSE_KEY} or pass token.",
        )

    if signing_secret and verify_signed_token(candidate, signing_secret):
        return LicenseStatus(
            tier="commercial_enterprise",
            valid=True,
            enforced=True,
            source="hmac_signed_token",
            reason="Valid HMAC-signed commercial license token.",
        )

    if vault_path is not None and vault_path.exists():
        vault = LicenseVault(vault_path)
        if vault.verify_license_token(candidate):
            return LicenseStatus(
                tier="commercial_enterprise",
                valid=True,
                enforced=True,
                source="sqlite_vault",
                reason="Valid commercial license token verified in SQLite WORM vault.",
            )

    if candidate.startswith(DEFAULT_KEY_PREFIX) and len(candidate) >= 24 and vault_path is None and not signing_secret:
        return LicenseStatus(
            tier="commercial_enterprise",
            valid=True,
            enforced=True,
            source="env_key_format",
            reason="Commercial key format accepted.",
        )

    return LicenseStatus(
        tier="commercial_required",
        valid=False,
        enforced=True,
        source="invalid_token",
        reason="Provided license token failed verification.",
    )


def require_pro_license(
    token: str | None = None,
    *,
    vault_path: Path | None = None,
    signing_secret: str | None = None,
    enforce: bool | None = None,
) -> LicenseStatus:
    """Verify commercial license and raise PermissionError if enforcement is active and invalid."""
    status = check_license(
        token=token,
        vault_path=vault_path,
        signing_secret=signing_secret,
        enforce=enforce,
    )
    if not status.valid:
        raise PermissionError(status.reason)
    return status
