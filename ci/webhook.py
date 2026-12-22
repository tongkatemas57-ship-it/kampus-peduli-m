"""Local-lab relay: accepts only GitHub-signed webhook POSTs, not Jenkins UI."""
import hashlib
import hmac
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SECRET = os.environ.get("WEBHOOK_SECRET", "").encode()

class Webhook(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        if self.path != "/github-webhook/":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2 * 1024 * 1024:
                raise ValueError
        except ValueError:
            return self.send_error(400)
        body = self.rfile.read(length)
        expected = "sha256=" + hmac.new(SECRET, body, hashlib.sha256).hexdigest()
        signature = self.headers.get("X-Hub-Signature-256", "")
        if not SECRET or not hmac.compare_digest(expected, signature):
            return self.send_error(403)
        if self.headers.get("X-GitHub-Event") not in ("push", "ping"):
            return self.send_error(400)
        headers = {name: self.headers[name] for name in
                   ("Content-Type", "X-GitHub-Event", "X-GitHub-Delivery",
                    "X-Hub-Signature", "X-Hub-Signature-256") if name in self.headers}
        try:
            req = urllib.request.Request("http://jenkins:8080/github-webhook/", body, headers, method="POST")
            with urllib.request.urlopen(req, timeout=20) as response:
                self.send_response(response.status)
                self.end_headers()
                self.wfile.write(b"Webhook forwarded\n")
        except urllib.error.HTTPError as e:
            self.send_error(e.code, "Jenkins rejected event")
        except (OSError, urllib.error.URLError):
            self.send_error(502, "Jenkins unavailable")

ThreadingHTTPServer(("0.0.0.0", 80), Webhook).serve_forever()
