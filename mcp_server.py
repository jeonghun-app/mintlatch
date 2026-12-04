"""Dependency-free MintLatch MCP server over standard input and output.

Run: python3 mcp_server.py
Only JSON-RPC messages are written to stdout. Diagnostics go to stderr.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "2024-11-05"
def saved_case(case_id: str):
    data = Path(__file__).resolve().parent / "site" / "data" / "cases.json"
    return next((case for case in json.loads(data.read_text())["cases"] if case["id"] == case_id), None)


def with_brief(case):
    from model_brief import rank_evidence
    return {**case, "evidenceBrief": rank_evidence(case)}


SERVER_INFO = {"name": "mintlatch", "version": "0.1.0"}

TOOLS = [
    {
        "name": "check_mint_mapping",
        "description": "Verify a claimed coin ID and mint address using MintLatch evidence.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "coin_id": {"type": "string", "minLength": 1, "maxLength": 200},
                "mint": {"type": "string", "minLength": 1, "maxLength": 200},
            },
            "required": ["coin_id", "mint"],
            "additionalProperties": False,
        },
    },
    {
        "name": "explain_case",
        "description": "Explain a MintLatch case from saved evidence: jup-match, swapped-mint, or native-btc.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case_id": {"type": "string", "minLength": 1, "maxLength": 200},
            },
            "required": ["case_id"],
            "additionalProperties": False,
        },
    },
]


def _response(request_id: Any, result: Any = None, error: dict[str, Any] | None = None) -> dict[str, Any]:
    message: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id}
    if error is not None:
        message["error"] = error
    else:
        message["result"] = result
    return message


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return _response(request_id, error={"code": code, "message": message})


def _valid_arguments(arguments: Any, required: tuple[str, ...]) -> bool:
    return (
        isinstance(arguments, dict)
        and set(arguments) == set(required)
        and all(isinstance(arguments[key], str) and 0 < len(arguments[key]) <= 200 for key in required)
    )


def _tool_result(value: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, separators=(",", ":"))}]}


def handle_message(message: Any) -> dict[str, Any] | None:
    """Handle one JSON-RPC message. Notifications have no response."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error(None, -32600, "Invalid Request")
    method = message.get("method")
    request_id = message.get("id")
    if not isinstance(method, str):
        return _error(request_id, -32600, "Invalid Request")
    if "id" not in message:
        return None
    if isinstance(request_id, bool) or not isinstance(request_id, (str, int)):
        return _error(None, -32600, "Invalid Request")
    params = message.get("params", {})
    if not isinstance(params, dict):
        return _error(request_id, -32602, "Invalid params")
    if method == "initialize":
        if params.get("protocolVersion") not in ("2024-11-05", "2025-03-26"):
            return _error(request_id, -32602, "Unsupported protocol version")
        return _response(request_id, {
            "protocolVersion": params["protocolVersion"],
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        })
    if method == "ping":
        return _response(request_id, {})
    if method == "tools/list":
        return _response(request_id, {"tools": TOOLS})
    if method != "tools/call":
        return _error(request_id, -32601, "Method not found")
    name = params.get("name")
    arguments = params.get("arguments", {})
    if name == "check_mint_mapping":
        if not _valid_arguments(arguments, ("coin_id", "mint")):
            return _error(request_id, -32602, "Invalid tool arguments")
        from mintlatch import check
        try:
            result = check(arguments["coin_id"], arguments["mint"])
        except ValueError as exc:
            return _response(request_id, {
                "content": [{"type": "text", "text": str(exc)}], "isError": True
            })
        return _response(request_id, _tool_result(with_brief(result)))
    if name == "explain_case":
        if not _valid_arguments(arguments, ("case_id",)):
            return _error(request_id, -32602, "Invalid tool arguments")
        case = saved_case(arguments["case_id"])
        if case is None:
            return _response(request_id, {"content": [{"type": "text", "text": "Case not found"}], "isError": True})
        return _response(request_id, _tool_result(with_brief(case)))
    return _error(request_id, -32602, "Unknown tool")


def serve(stdin: Any = sys.stdin, stdout: Any = sys.stdout, stderr: Any = sys.stderr) -> None:
    for line in stdin:
        try:
            message = json.loads(line)
            response = handle_message(message)
        except json.JSONDecodeError:
            response = _error(None, -32700, "Parse error")
        except Exception as exc:
            print("MintLatch MCP error: " + str(exc), file=stderr)
            response = _error(None, -32603, "Internal error")
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            stdout.flush()


if __name__ == "__main__":
    serve()
