"""Expose a mounted workflow Unix socket to a native client on local TCP."""

from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
import socket
from threading import Thread

from workflow_portkey import MAX_BODY_BYTES, MAX_RESPONSE_BYTES


class UnixConnection(HTTPConnection):
    def __init__(self, socket_path):
        super().__init__("localhost", timeout=65)
        self.socket_path = str(socket_path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.socket_path)


@contextmanager
def workflow_socket_relay(socket_path):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def log_message(self, *_args):
            pass

        def do_POST(self):
            lengths = self.headers.get_all("Content-Length", [])
            if (len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,6}", lengths[0])
                    or self.headers.get_all("Transfer-Encoding")):
                self.send_error(400)
                return
            size = int(lengths[0])
            if not 0 < size <= MAX_BODY_BYTES:
                self.send_error(413)
                return
            headers = {}
            for key in ("Authorization", "x-api-key"):
                values = self.headers.get_all(key, [])
                if len(values) > 1:
                    self.send_error(400)
                    return
                if values:
                    headers[key] = values[0]
            connection = UnixConnection(socket_path)
            try:
                body = self.rfile.read(size)
                if len(body) != size:
                    self.send_error(400)
                    return
                connection.request("POST", self.path, body, headers)
                with connection.getresponse() as response:
                    reply = response.read(MAX_RESPONSE_BYTES + 1)
                    status = response.status
                    kind = response.getheader("Content-Type")
            except (HTTPException, OSError):
                self.send_error(502)
                return
            finally:
                connection.close()
            if len(reply) > MAX_RESPONSE_BYTES or kind not in ("application/json", "text/event-stream"):
                self.send_error(502)
                return
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()
