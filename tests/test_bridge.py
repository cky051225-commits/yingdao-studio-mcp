import io
import json
import os
import unittest
from unittest.mock import patch

import server


def request(method, params=None, request_id=1):
    return server.process_request(json.dumps({
        "jsonrpc": "2.0",
        "id": request_id,
        "method": method,
        "params": params if params is not None else {},
    }))


class ProtocolTests(unittest.TestCase):
    def test_initialize_preserves_supported_protocol_and_request_id(self):
        response = request("initialize", {"protocolVersion": "2025-11-25"}, request_id="client")
        self.assertEqual(response["id"], "client")
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(response["result"]["serverInfo"]["version"], server.VERSION)

    def test_notification_has_no_response(self):
        self.assertIsNone(server.process_request(
            '{"jsonrpc":"2.0","method":"notifications/initialized"}'
        ))

    def test_protocol_errors(self):
        examples = (
            (server.process_request("{"), -32700),
            (server.process_request("[]"), -32600),
            (request("unknown/method"), -32601),
            (request("tools/list", []), -32602),
        )
        for response, code in examples:
            with self.subTest(code=code):
                self.assertEqual(response["error"]["code"], code)

    def test_sse_joins_each_event_and_ignores_heartbeat(self):
        stream = io.BytesIO(
            b': heartbeat\r\n\r\n'
            b'data: {"id": 1,\r\ndata: "result": {}}\r\n\r\n'
            b'data: {"id": 2, "result": {}}\r\n'
        )
        self.assertEqual(
            [json.loads(payload)["id"] for payload in server.iter_sse_data(stream)],
            [1, 2],
        )


class ToolTests(unittest.TestCase):
    @patch.dict(os.environ, {"YINGDAO_STUDIO_READ_ONLY": "0"})
    def test_full_tool_catalog(self):
        self.assertEqual(len(request("tools/list")["result"]["tools"]), 12)

    @patch.dict(os.environ, {"YINGDAO_STUDIO_READ_ONLY": "1"})
    def test_read_only_tools_are_filtered_and_cannot_be_called_directly(self):
        items = request("tools/list")["result"]["tools"]
        self.assertEqual(len(items), 7)
        self.assertTrue(all(item["annotations"]["readOnlyHint"] for item in items))
        with patch.object(server, "init") as connect:
            for name in ("yd_command", "yd_write", "yd_run", "yd_save", "yd_create"):
                with self.subTest(name=name):
                    reply = request("tools/call", {"name": name, "arguments": {}})
                    self.assertTrue(reply["result"]["isError"])
                    self.assertIn("YINGDAO_STUDIO_READ_ONLY", reply["result"]["content"][0]["text"])
            connect.assert_not_called()

    @patch.dict(os.environ, {"YINGDAO_STUDIO_READ_ONLY": "0"})
    def test_write_stops_if_active_app_changed(self):
        with patch.object(server, "init"), patch.object(server, "call") as call:
            call.return_value = server.result({"app": {"app_id": "other-app"}})
            reply = request("tools/call", {
                "name": "yd_write",
                "arguments": {"app_id": "expected-app", "flow": "main", "source": "pass"},
            })
            self.assertTrue(reply["result"]["isError"])
            call.assert_called_once_with("app info")


if __name__ == "__main__":
    unittest.main()
