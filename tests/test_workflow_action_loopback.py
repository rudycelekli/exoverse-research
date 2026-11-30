import http.client
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/exoverse/bin"))

from workflow_action_loopback import action_loopback
from workflow_socket_relay import workflow_socket_relay


class ActionLoopbackTest(unittest.TestCase):
    def test_two_endpoints_require_separate_turn_tokens(self):
        for agent in ("claude", "codex"):
            with self.subTest(agent=agent):
                bridge = Mock()
                bridge.respond.return_value = b"event: completed\n\n"
                with action_loopback(agent, bridge) as endpoint:
                    address = urlsplit(endpoint.base_url)
                    self.assertEqual(address.hostname, "127.0.0.1")
                    key = "x-api-key" if agent == "claude" else "Authorization"
                    value = endpoint.token if agent == "claude" else "Bearer " + endpoint.token

                    def post(headers):
                        connection = http.client.HTTPConnection(address.hostname, address.port, timeout=2)
                        try:
                            connection.request("POST", "/fixture", b"{}", headers)
                            response = connection.getresponse()
                            return response.status, response.getheader("Content-Type"), response.read()
                        finally:
                            connection.close()

                    self.assertEqual(post({key: "wrong"})[0], 401)
                    self.assertEqual(post({key: value, "Content-Length": "999999"})[0], 413)
                    bridge.respond.assert_not_called()
                    self.assertEqual(post({key: value}), (200, "text/event-stream", bridge.respond.return_value))
                    bridge.respond.assert_called_once_with("/fixture", b"{}")
                    self.assertNotIn(endpoint.token, repr(endpoint))

    def test_unix_listener_has_no_tcp_endpoint_and_authenticates(self):
        import socket
        import tempfile

        class UnixHTTPConnection(http.client.HTTPConnection):
            def __init__(self, path):
                super().__init__("localhost", timeout=2)
                self.path = path

            def connect(self):
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.settimeout(self.timeout)
                self.sock.connect(self.path)

        bridge = Mock()
        bridge.respond.return_value = b"event: completed\n\n"
        with tempfile.TemporaryDirectory(dir="/tmp") as folder:
            path = Path(folder) / "action.sock"
            with action_loopback("codex", bridge, socket_path=path) as endpoint:
                self.assertEqual(endpoint.base_url, "")
                for token, status in (("wrong", 401), (endpoint.token, 200)):
                    connection = UnixHTTPConnection(endpoint.socket_path)
                    try:
                        # Rejected requests close the socket before consuming a body.
                        body = b"{}" if status == 200 else None
                        connection.request("POST", "/v1/responses", body, {"Authorization": "Bearer " + token})
                        with connection.getresponse() as receipt:
                            self.assertEqual(receipt.status, status)
                            receipt.read()
                    finally:
                        connection.close()
                with workflow_socket_relay(endpoint.socket_path) as relay:
                    address = urlsplit(relay)
                    with_response = http.client.HTTPConnection(address.hostname, address.port, timeout=2)
                    try:
                        with_response.request("POST", "/v1/responses", b"{}",
                                              {"Authorization": "Bearer " + endpoint.token})
                        with with_response.getresponse() as response:
                            self.assertEqual(response.status, 200)
                            self.assertEqual(response.read(), bridge.respond.return_value)
                    finally:
                        with_response.close()
                self.assertEqual(bridge.respond.call_count, 2)
            self.assertFalse(path.exists())
