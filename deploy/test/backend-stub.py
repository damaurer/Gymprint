"""Platzhalter für Gymprint hinter Caddy in deploy/test/proxy.test.sh (#123): Startseite mit eigener CSP, Antwort
ohne Sicherheitsheader, readiness und ein Ereignisstrom wie /api/ai/runs/*/events (Herzschlag alle HEARTBEAT Sekunden,
Ende nach SSE_SECONDS)."""

import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SSE_SECONDS = float(os.environ.get("SSE_SECONDS", "30"))
HEARTBEAT = float(os.environ.get("HEARTBEAT", "15"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_text(self, status, body, headers=()):
        data = body.encode()
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/management/health/readiness":
            self.send_text(200, '{"status":"UP"}')
        elif path == "/plain":
            self.send_text(502, "ohne Header")
        elif path.startswith("/api/ai/runs/") and path.endswith("/events"):
            self.stream()
        elif path == "/redirect":
            self.send_text(302, "", [("Location", "https://login.example.org/auth?state=GEHEIMER-STATE")])
        else:
            self.send_text(200, "app", [("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")])

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        start = time.monotonic()
        number = 0
        while True:
            chunk = f"id: {number}\nevent: heartbeat\ndata: {time.time():.3f}\n\n".encode()
            self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
            self.wfile.flush()
            number += 1
            if time.monotonic() - start >= SSE_SECONDS:
                break
            time.sleep(min(HEARTBEAT, max(0.0, SSE_SECONDS - (time.monotonic() - start))))
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
