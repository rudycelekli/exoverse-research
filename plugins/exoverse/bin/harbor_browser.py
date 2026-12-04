"""Serve the Harbor verifier to a browser on loopback only."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
from secrets import token_urlsafe

from harbor_rubric import browser_report, verify_evidence
from workflow_study import EVIDENCE_LIMIT

PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<title>Verify Harbor evidence</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{font:1rem/1.55 system-ui;margin:3rem auto;padding:0 1rem;max-width:52rem}
label{display:block;margin-top:1rem}input,button{font:inherit}button{margin-top:1rem}
iframe{width:100%;height:65vh;border:1px solid #888}
</style>
<main><h1>Verify Harbor evidence</h1>
<form id="review">
<label for="receipt">Linked Harbor receipt</label>
<input type="file" id="receipt" accept=".json,application/json" required>
<label for="seal">Trusted SHA-256 fingerprint</label>
<input id="seal" pattern="[a-f0-9]{64}" size="32" required>
<div><button>Verify offline</button></div>
</form>
<p id="status" role="status"></p>
<iframe id="report" title="Verified comparison" sandbox hidden></iframe>
</main>
<script nonce="NONCE">
const form = document.querySelector('#review');
const report = document.querySelector('#report');
const status = document.querySelector('#status');
form.addEventListener('submit', async event => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  report.hidden = true;
  report.removeAttribute('srcdoc');
  status.textContent = 'Verifying…';
  try {
    const file = document.querySelector('#receipt').files[0];
    if (file.size > LIMIT) throw new Error('Receipt exceeds 256 KiB.');
    const response = await fetch('verify', {
      method: 'POST',
      headers: {'Content-Type': 'application/octet-stream',
                'X-Receipt-SHA256': document.querySelector('#seal').value},
      body: file
    });
    if (!response.ok) throw new Error((await response.json()).error);
    report.srcdoc = await response.text();
    report.hidden = false;
    status.textContent = 'Verified offline.';
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
</script></html>
"""


class ReviewHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def send_content(self, status, mime, body, policy="default-src 'none'"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", policy)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def error(self, status, message):
        self.send_content(status, "application/json", json.dumps({"error": message}).encode())

    def permitted(self, path):
        return self.headers.get("Host") == self.server.authority and self.path == path

    def do_GET(self):
        if not self.permitted(self.server.path):
            return self.error(404, "Page unavailable.")
        nonce = token_urlsafe(24)
        body = PAGE.replace("NONCE", nonce).replace("LIMIT", str(EVIDENCE_LIMIT)).encode()
        self.send_content(200, "text/html; charset=utf-8", body,
                          f"default-src 'none'; script-src 'nonce-{nonce}'; "
                          "style-src 'unsafe-inline'; connect-src 'self'; frame-src 'self'; "
                          "frame-ancestors 'none'; form-action 'none'; base-uri 'none'")

    def do_POST(self):
        if (not self.permitted(self.server.path + "verify")
                or self.headers.get("Origin") != f"http://{self.server.authority}"
                or self.headers.get("Content-Type") != "application/octet-stream"):
            return self.error(403, "Open the local review page to verify evidence.")
        fingerprint = self.headers.get("X-Receipt-SHA256", "")
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
            return self.error(400, "Enter a trusted SHA-256 fingerprint.")
        if (self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,6}", length)
                or not 0 < int(length) <= EVIDENCE_LIMIT):
            return self.error(400, "Supply a receipt up to 256 KiB.")
        try:
            receipt = verify_evidence(self.rfile.read(int(length)), fingerprint)
            report = browser_report(receipt, fingerprint).encode()
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError):
            return self.error(422, "The receipt did not verify against the supplied fingerprint and replay.")
        self.send_content(200, "text/html; charset=utf-8", report)


def serve():
    with HTTPServer(("127.0.0.1", 0), ReviewHandler) as server:
        server.authority = f"127.0.0.1:{server.server_port}"
        server.path = f"/{token_urlsafe(24)}/"
        print(f"http://{server.authority}{server.path}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return 0
