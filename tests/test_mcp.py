import io
import json
import sys
import types
import unittest
from unittest.mock import patch

import mcp_server


class MCPTests(unittest.TestCase):
    def test_handshake_ping_and_tools(self):
        for version in ("2024-11-05", "2025-03-26"):
            result = mcp_server.handle_message({
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": version},
            })
            self.assertEqual(result["result"]["protocolVersion"], version)
            self.assertEqual(result["result"]["serverInfo"]["name"], "mintlatch")
        self.assertEqual(
            mcp_server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"], {}
        )
        names = {tool["name"] for tool in mcp_server.handle_message({
            "jsonrpc": "2.0", "id": 3, "method": "tools/list"
        })["result"]["tools"]}
        self.assertEqual(names, {"check_mint_mapping", "explain_case"})

    def test_tool_call_and_typed_arguments(self):
        fake = types.ModuleType("mintlatch")
        def fake_check(coin_id, mint):
            if coin_id == "invalid":
                raise ValueError("Invalid mint")
            return {"claim": {"coinId": coin_id, "mint": mint}, "verdict": "review"}
        fake.check = fake_check
        with patch.dict(sys.modules, {"mintlatch": fake}):
            result = mcp_server.handle_message({
                "jsonrpc": "2.0", "id": "call", "method": "tools/call",
                "params": {"name": "check_mint_mapping", "arguments": {"coin_id": "coin", "mint": "mint"}},
            })
            self.assertEqual(json.loads(result["result"]["content"][0]["text"])["claim"]["coinId"], "coin")
            case = mcp_server.handle_message({
                "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "explain_case", "arguments": {"case_id": "swapped-mint"}},
            })
            self.assertEqual(json.loads(case["result"]["content"][0]["text"])["verdict"], "MISMATCH")
            saved = json.loads(case["result"]["content"][0]["text"])
            self.assertEqual(saved["reasonCode"], "DIFFERENT_MINT")
            self.assertEqual([x["id"] for x in saved["sources"]], ["CG", "REV", "SOL"])
            self.assertEqual(saved["evidenceBrief"]["evidenceIds"], ["CG", "REV", "SOL"])
            invalid = mcp_server.handle_message({
                "jsonrpc": "2.0", "id": 6, "method": "tools/call",
                "params": {"name": "check_mint_mapping", "arguments": {"coin_id": "invalid", "mint": "x"}},
            })
            self.assertTrue(invalid["result"]["isError"])
        for arguments in ({"coin_id": 1, "mint": "x"}, {"coin_id": "x"}, {
            "coin_id": "x", "mint": "y", "extra": "z"
        }):
            error = mcp_server.handle_message({
                "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                "params": {"name": "check_mint_mapping", "arguments": arguments},
            })
            self.assertEqual(error["error"]["code"], -32602)

    def test_stdio_has_only_protocol_messages(self):
        input_lines = '\n'.join([
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            '{"bad"',
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}),
        ]) + '\n'
        out, err = io.StringIO(), io.StringIO()
        mcp_server.serve(io.StringIO(input_lines), out, err)
        messages = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual([message.get("id") for message in messages], [None, 1])
        self.assertEqual(messages[0]["error"]["code"], -32700)
        self.assertEqual(err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
