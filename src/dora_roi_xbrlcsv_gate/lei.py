"""ISO 17442 LEI checksum validation and optional GLEIF API v1 client (zero third-party deps)."""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request
from dataclasses import replace

from .models import LeiCheckResult

try:
    import dora_roi_core  # type: ignore[import-not-found]

    _HAS_RUST_CORE = True
except ImportError:
    _HAS_RUST_CORE = False


def validate_lei_checksum(lei: str) -> bool:
    """Validate an ISO 17442 Legal Entity Identifier (LEI) using mod-97-10 checksum."""
    if _HAS_RUST_CORE:
        return bool(dora_roi_core.validate_lei_checksum(lei))

    if len(lei) != 20 or not lei.isascii() or not lei.isalnum() or not lei[18:].isdigit():
        return False

    remainder = 0
    for ch in lei.upper():
        if ch.isdigit():
            remainder = (remainder * 10 + (ord(ch) - 48)) % 97
        else:
            val = ord(ch) - 55  # 'A' (65) -> 10
            remainder = (remainder * 100 + val) % 97
    return remainder == 1


def batch_find_invalid_leis(leis: list[str]) -> list[int]:
    """Return 0-based indices of LEI strings failing ISO 17442 mod-97-10 validation."""
    if _HAS_RUST_CORE:
        return [int(idx) for idx in dora_roi_core.batch_find_invalid_leis(leis)]
    return [idx for idx, lei in enumerate(leis) if not validate_lei_checksum(lei)]


class GleifClient:
    """Stateless GLEIF API v1 client using stdlib urllib.request with caching and explicit timeouts."""

    BASE_URL = "https://api.gleif.org/api/v1/lei-records"
    DEFAULT_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; dora-roi-xbrlcsv-gate/1.0.0; "
            "+https://github.com/skupriienko/dora-roi-xbrlcsv-gate)"
        ),
        "Accept": "application/vnd.api+json, application/json;q=0.9",
        "Accept-Language": "en-GB,en;q=0.9",
    }

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout
        self._cache: dict[str, LeiCheckResult] = {}

    def check_lei_sync(self, lei: str) -> LeiCheckResult:
        """Synchronously check ISO 17442 checksum and query GLEIF API for live registration status."""
        normalized = lei.strip().upper()
        if not validate_lei_checksum(normalized):
            return LeiCheckResult(lei=normalized, checksum_valid=False)

        if normalized in self._cache:
            return replace(self._cache[normalized], cached=True)

        url = f"{self.BASE_URL}/{normalized}"
        req = urllib.request.Request(url, headers=self.DEFAULT_HEADERS, method="GET")  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:  # noqa: S310
                status_code = int(resp.status)
                body = json.loads(resp.read().decode("utf-8"))
            if status_code == 200:
                data = body.get("data", {}).get("attributes", {})
                status = str(data.get("registration", {}).get("status", "UNKNOWN"))
                name_raw = data.get("entity", {}).get("legalName", {}).get("name")
                name = str(name_raw) if name_raw is not None else None
                result = LeiCheckResult(
                    lei=normalized,
                    checksum_valid=True,
                    gleif_status=status,
                    entity_name=name,
                )
            else:
                result = LeiCheckResult(
                    lei=normalized,
                    checksum_valid=True,
                    gleif_status=f"HTTP_{status_code}",
                )
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                result = LeiCheckResult(lei=normalized, checksum_valid=True, gleif_status="NOT_FOUND")
            else:
                result = LeiCheckResult(lei=normalized, checksum_valid=True, gleif_status=f"HTTP_{exc.code}")

        self._cache[normalized] = result
        return result

    async def check_lei(self, lei: str) -> LeiCheckResult:
        """Asynchronously check ISO 17442 checksum and query GLEIF API."""
        return await asyncio.to_thread(self.check_lei_sync, lei)


def check_health_url(url: str, timeout: float = 5.0) -> bool:
    """Synchronous healthcheck probe using stdlib urllib.request."""
    if not url.startswith(("http://", "https://")):
        return False
    req = urllib.request.Request(url, headers=GleifClient.DEFAULT_HEADERS, method="GET")  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return int(resp.status) == 200
    except Exception:
        return False
