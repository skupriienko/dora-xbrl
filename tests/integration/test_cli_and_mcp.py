"""Integration tests for CLI commands and MCP 2026-07-28 stdio JSON-RPC 2.0 server."""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

from conftest import VALID_LEI, build_valid_15_tables, build_valid_zip_bytes

from dora_roi_xbrlcsv_gate.cli import main as cli_main
from dora_roi_xbrlcsv_gate.mcp_server import MCP_PROTOCOL_VERSION, serve_stdio


def test_cli_end_to_end(tmp_path: Path, capsys: object) -> None:
    zip_path = tmp_path / "valid_roi.zip"
    zip_path.write_bytes(build_valid_zip_bytes())

    assert cli_main(["selftest", "--json"]) == 0
    assert cli_main(["version", "--json"]) == 0
    assert cli_main(["rules", "--json"]) == 0
    assert cli_main(["inspect", str(zip_path), "--json"]) == 0
    assert cli_main(["audit", str(zip_path), "--json"]) == 0
    assert cli_main(["validate", str(zip_path), "--json"]) == 0
    assert cli_main(["lei", VALID_LEI, "--json"]) == 0
    assert cli_main(["lei", "5493001KJTIIGC8Y1R99"]) == 1
    assert cli_main(["benchmark", "--iterations", "20", "--json"]) == 0

    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert '"ok": true' in captured.out
    assert '"table_count": 15' in captured.out


def test_mcp_stdio_protocol_and_all_tools(tmp_path: Path) -> None:
    zip_bytes = build_valid_zip_bytes()
    zip_path = tmp_path / "roi.zip"
    zip_path.write_bytes(zip_bytes)

    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": MCP_PROTOCOL_VERSION}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "dora_validate_lei", "arguments": {"lei": VALID_LEI}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "dora_validate_tables", "arguments": {"tables": build_valid_15_tables()}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "dora_audit_zip",
                "arguments": {"zip_base64": base64.b64encode(zip_bytes).decode("ascii")},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "dora_inspect_zip", "arguments": {"zip_path": str(zip_path)}},
        },
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "dora_list_rules", "arguments": {"include_templates": True}},
        },
    ]
    stdin_buf = io.BytesIO(b"".join((json.dumps(r) + "\n").encode("utf-8") for r in requests))
    stdout_buf = io.BytesIO()

    assert serve_stdio(stdin=stdin_buf, stdout=stdout_buf) == 0

    responses = [json.loads(line) for line in stdout_buf.getvalue().decode("utf-8").splitlines() if line.strip()]
    assert len(responses) == 7  # notification produces no response
    assert responses[0]["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
    tools = responses[1]["result"]["tools"]
    assert len(tools) >= 5
    for tool_resp in responses[2:]:
        assert tool_resp["result"]["isError"] is False
