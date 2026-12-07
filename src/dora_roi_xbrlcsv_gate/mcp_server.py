"""MCP 2026-07-28 stdio JSON-RPC 2.0 server for EU DORA RoI xBRL-CSV & LEI/DPM Gate."""

from __future__ import annotations

import base64
import binascii
import json
import sys
from pathlib import Path
from typing import Any, BinaryIO

from .lei import batch_find_invalid_leis, validate_lei_checksum
from .models import DORA_ROI_RULES, DORA_ROI_TABLES
from .validator import DoraRoiValidator, TableInput

MCP_PROTOCOL_VERSION = "2026-07-28"
MAX_MESSAGE_BYTES = 4 * 1024 * 1024  # 4 MiB stdio frame guard
SERVER_NAME = "dora-roi-xbrlcsv-gate"
SERVER_VERSION = "1.0.0"

_TOOLS: list[dict[str, Any]] = [
    {
        "name": "dora_validate_lei",
        "description": "Validate one or more ISO 17442 Legal Entity Identifiers (LEI) using mod-97-10 checksum.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lei": {"type": "string", "description": "Single 20-character LEI string."},
                "leis": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional list of LEIs for batch validation.",
                },
            },
        },
    },
    {
        "name": "dora_validate_tables",
        "description": "Validate a dictionary of DORA RoI tables (B_01.01..B_99.01) across ITS (EU) 2024/2956 rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tables": {
                    "type": "object",
                    "description": "Mapping of template code (e.g. 'b_01.01') to list of row dicts.",
                }
            },
            "required": ["tables"],
        },
    },
    {
        "name": "dora_audit_zip",
        "description": "Audit a DORA RoI xBRL-CSV ZIP archive from a file path or base64 payload.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "zip_path": {"type": "string", "description": "Path to DORA RoI ZIP archive on disk."},
                "zip_base64": {"type": "string", "description": "Base64-encoded DORA RoI ZIP archive."},
            },
        },
    },
    {
        "name": "dora_inspect_zip",
        "description": "Inspect structure, OEF metadata, parameters, and row counts of a DORA RoI ZIP archive.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "zip_path": {"type": "string", "description": "Path to DORA RoI ZIP archive on disk."},
                "zip_base64": {"type": "string", "description": "Base64-encoded DORA RoI ZIP archive."},
            },
        },
    },
    {
        "name": "dora_list_rules",
        "description": "List canonical 15 DORA RoI templates (B_01.01..B_99.01) and deterministic validation rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_templates": {"type": "boolean", "default": True},
            },
        },
    },
]


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_text_result(payload: Any, *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "isError": is_error,
    }


def _load_zip_payload(arguments: dict[str, Any]) -> bytes:
    zip_path = arguments.get("zip_path")
    zip_b64 = arguments.get("zip_base64")
    if isinstance(zip_path, str) and zip_path.strip():
        path = Path(zip_path)
        if not path.is_file():
            raise FileNotFoundError(f"ZIP archive not found: {zip_path}")
        data = path.read_bytes()
    elif isinstance(zip_b64, str) and zip_b64.strip():
        try:
            data = base64.b64decode(zip_b64, validate=True)
        except binascii.Error as exc:
            raise ValueError(f"Invalid base64 ZIP payload: {exc}") from exc
    else:
        raise ValueError("Provide either 'zip_path' or 'zip_base64'.")
    if len(data) > MAX_MESSAGE_BYTES:
        raise ValueError(f"ZIP payload exceeds {MAX_MESSAGE_BYTES} byte limit.")
    return data


def _dispatch_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    validator = DoraRoiValidator()

    if name == "dora_validate_lei":
        lei = arguments.get("lei")
        leis = arguments.get("leis")
        if isinstance(lei, str):
            norm = lei.strip().upper()
            return _tool_text_result({"lei": norm, "checksum_valid": validate_lei_checksum(norm)})
        if isinstance(leis, list):
            str_leis = [str(item).strip().upper() for item in leis]
            invalid_indices = batch_find_invalid_leis(str_leis)
            return _tool_text_result(
                {
                    "total": len(str_leis),
                    "invalid_count": len(invalid_indices),
                    "invalid_indices": invalid_indices,
                    "all_valid": len(invalid_indices) == 0,
                }
            )
        return _tool_text_result({"error": "Provide 'lei' (str) or 'leis' (list[str])."}, is_error=True)

    if name == "dora_validate_tables":
        raw_tables = arguments.get("tables")
        if not isinstance(raw_tables, dict):
            return _tool_text_result(
                {"error": "'tables' must be an object mapping table names to rows."},
                is_error=True,
            )
        coerced: dict[str, TableInput] = {}
        for k, v in raw_tables.items():
            if not isinstance(v, list):
                return _tool_text_result({"error": f"Table '{k}' must be a list of row objects."}, is_error=True)
            coerced[str(k)] = [
                {str(ck): "" if cv is None else str(cv) for ck, cv in row.items()}
                for row in v
                if isinstance(row, dict)
            ]
        report = validator.validate_tables(coerced)
        return _tool_text_result(report.to_dict(), is_error=not report.valid)

    if name == "dora_audit_zip":
        try:
            payload = _load_zip_payload(arguments)
        except (FileNotFoundError, ValueError) as exc:
            return _tool_text_result({"error": str(exc)}, is_error=True)
        report = validator.validate_zip_bytes(payload)
        return _tool_text_result(report.to_dict(), is_error=not report.valid)

    if name == "dora_inspect_zip":
        try:
            payload = _load_zip_payload(arguments)
        except (FileNotFoundError, ValueError) as exc:
            return _tool_text_result({"error": str(exc)}, is_error=True)
        summary = validator.inspect_zip_bytes(payload)
        return _tool_text_result(summary, is_error=not bool(summary.get("valid_zip", False)))

    if name == "dora_list_rules":
        include_templates = bool(arguments.get("include_templates", True))
        rules_payload: dict[str, Any] = {
            "rule_count": len(DORA_ROI_RULES),
            "rules": DORA_ROI_RULES,
        }
        if include_templates:
            rules_payload["template_count"] = len(DORA_ROI_TABLES)
            rules_payload["templates"] = DORA_ROI_TABLES
        return _tool_text_result(rules_payload)

    return _tool_text_result({"error": f"Unknown tool: {name}"}, is_error=True)


def handle_jsonrpc(request: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single MCP JSON-RPC 2.0 request dict and return response dict (or None for notifications)."""
    req_id = request.get("id")
    method = request.get("method")
    if request.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return _jsonrpc_error(req_id, -32600, "Invalid Request: expected jsonrpc='2.0' and string method.")

    params = request.get("params")
    if params is None:
        params_dict: dict[str, Any] = {}
    elif isinstance(params, dict):
        params_dict = params
    else:
        return _jsonrpc_error(req_id, -32602, "Invalid params: expected JSON object.")

    if method == "notifications/initialized" or method.startswith("notifications/"):
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": _TOOLS})

    if method == "tools/call":
        tool_name = params_dict.get("name")
        arguments = params_dict.get("arguments", {})
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid tools/call params: expected 'name' and 'arguments' object.")
        if tool_name not in {t["name"] for t in _TOOLS}:
            return _jsonrpc_error(req_id, -32601, f"Tool not found: {tool_name}")
        return _jsonrpc_result(req_id, _dispatch_tool(tool_name, arguments))

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def handle_raw_line(raw_line: bytes) -> bytes | None:
    """Process a single raw UTF-8 JSON-RPC line with strict 4 MiB guard."""
    if len(raw_line) > MAX_MESSAGE_BYTES:
        err = _jsonrpc_error(None, -32600, f"Message exceeds maximum allowed size of {MAX_MESSAGE_BYTES} bytes.")
        return (json.dumps(err) + "\n").encode("utf-8")

    stripped = raw_line.strip()
    if not stripped:
        return None

    try:
        parsed = json.loads(stripped.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        err = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
        return (json.dumps(err) + "\n").encode("utf-8")

    if not isinstance(parsed, dict):
        err = _jsonrpc_error(None, -32600, "Invalid Request: expected JSON object.")
        return (json.dumps(err) + "\n").encode("utf-8")

    resp = handle_jsonrpc(parsed)
    if resp is None:
        return None
    return (json.dumps(resp) + "\n").encode("utf-8")


def serve_stdio(stdin: BinaryIO | None = None, stdout: BinaryIO | None = None) -> int:
    """Run the MCP stdio JSON-RPC 2.0 loop until EOF."""
    in_stream = stdin or sys.stdin.buffer
    out_stream = stdout or sys.stdout.buffer

    while True:
        raw_line = in_stream.readline(MAX_MESSAGE_BYTES + 1)
        if not raw_line:
            break
        if len(raw_line) > MAX_MESSAGE_BYTES and not raw_line.endswith(b"\n"):
            # Drain remainder of oversized line safely without buffering unbounded memory.
            while True:
                chunk = in_stream.read(65536)
                if not chunk or b"\n" in chunk:
                    break
        response_bytes = handle_raw_line(raw_line)
        if response_bytes is not None:
            out_stream.write(response_bytes)
            out_stream.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for dora-roi-xbrlcsv-gate-mcp."""
    _ = argv
    return serve_stdio()


if __name__ == "__main__":
    sys.exit(main())
