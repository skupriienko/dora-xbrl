"""Fuzz tests for ZIP parsing, LEI checksums, and MCP 4 MiB stdio JSON-RPC guard."""

from __future__ import annotations

import random

from dora_roi_xbrlcsv_gate import DoraRoiValidator, validate_lei_checksum
from dora_roi_xbrlcsv_gate.mcp_server import MAX_MESSAGE_BYTES, handle_raw_line


def test_fuzz_zip_bytes_never_raises() -> None:
    validator = DoraRoiValidator()
    rng = random.Random(42)  # noqa: S311
    for size in (0, 1, 16, 128, 1024):
        payload = bytes(rng.randrange(0, 256) for _ in range(size))
        report = validator.validate_zip_bytes(payload)
        assert report.valid is False
        assert report.error_count >= 1
        summary = validator.inspect_zip_bytes(payload)
        assert summary["valid_zip"] is False


def test_fuzz_lei_arbitrary_strings_never_raises() -> None:
    rng = random.Random(1337)  # noqa: S311
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*()-_ \n\t"
    for _ in range(200):
        length = rng.randint(0, 30)
        candidate = "".join(rng.choice(alphabet) for _ in range(length))
        result = validate_lei_checksum(candidate)
        assert isinstance(result, bool)


def test_fuzz_mcp_raw_line_and_4mib_guard() -> None:
    # Oversized >4 MiB line must be rejected cleanly with -32600
    oversized = b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"pad":"' + (b"x" * MAX_MESSAGE_BYTES) + b'"}}\n'
    resp_bytes = handle_raw_line(oversized)
    assert resp_bytes is not None
    assert b"-32600" in resp_bytes

    # Malformed JSON / non-UTF8 / non-object JSON must return JSON-RPC error, never raise
    for bad in (b"{not-json\n", b"\xff\xfe\xfd\n", b"[1, 2, 3]\n", b'{"jsonrpc":"1.0"}\n'):
        out = handle_raw_line(bad)
        assert out is not None
        assert b'"error"' in out
