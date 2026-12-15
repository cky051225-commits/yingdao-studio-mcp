import io
import json
import os
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import patch

from yingdao_studio_mcp import server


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


class StudioHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path != server.STUDIO_PATH:
            self.send_error(404)
            return
        if body["method"] == "initialize":
            self.send_response(200)
            self.send_header("Mcp-Session-Id", "test-session")
            self.end_headers()
            self.wfile.write(json.dumps({
                "jsonrpc": "2.0", "id": body["id"], "result": {
                    "serverInfo": {"name": server.STUDIO_NAME}, "protocolVersion": server.DEFAULT_PROTOCOL
                },
            }).encode())
        elif self.headers.get("Mcp-Session-Id") == "test-session":
            self.send_response(202)
            self.end_headers()
        else:
            self.send_error(400)

    def log_message(self, *args):
        pass


@contextmanager
def fake_studio():
    with HTTPServer(("127.0.0.1", 0), StudioHandler) as http:
        worker = Thread(target=http.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        try:
            yield http.server_port
        finally:
            http.shutdown()
            worker.join()


class DiscoveryTests(unittest.TestCase):
    def test_only_ipv4_listeners_owned_by_studio(self):
        tasks = '"ShadowBot.Shell.exe","2020","Console","1","123 MB"\n"other.exe","101","Console","1","1 MB"'
        tcp = """
        TCP 127.0.0.1:52001 0.0.0.0:0 LISTENING 2020
        TCP 0.0.0.0:52002 0.0.0.0:0 LISTENING 2020
        TCP 127.0.0.1:52003 0.0.0.0:0 LISTENING 101
        TCP 127.0.0.1:52004 127.0.0.1:443 ESTABLISHED 2020
        """
        self.assertEqual(server.studio_listeners(tasks, tcp), [52001, 52002])

    def test_discovers_replacement_after_cached_listener_closes(self):
        with patch.dict(os.environ), patch.object(server, "studio_port", None):
            os.environ.pop("YINGDAO_STUDIO_PORT", None)
            with fake_studio() as replacement:
                with fake_studio() as original, patch.object(server, "discover_ports", return_value=[original]):
                    server.init()
                    self.assertEqual(server.studio_port, original)
                with patch.object(server, "discover_ports", return_value=[replacement]):
                    server.init()
                    self.assertEqual(server.studio_port, replacement)

    @patch.dict(os.environ, {"YINGDAO_STUDIO_PORT": "42500"})
    def test_explicit_port_skips_discovery(self):
        with patch.object(server, "studio_port", None), patch.object(server, "open_session") as handshake:
            with patch.object(server, "discover_ports") as discover:
                server.init()
            handshake.assert_called_once_with(42500)
            discover.assert_not_called()


if __name__ == "__main__":
    unittest.main()
