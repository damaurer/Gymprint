"""Platzhalter für Gymprint in ops/monitoring/test/probe.test.sh (#124): Gesundheit und Metriken wie die Anwendung,
steuerbar über POST /stub/<zustand> (up, down, errors, anonymization, ok). Zähler wachsen mit der Zeit, damit
Prometheus Raten berechnen kann; die Namen entsprechen der echten Ausgabe von /management/prometheus."""

import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get("TOKEN", "")
state = {"health": "UP", "errors": False, "anonymization": 0}
counters = {"ok": 0.0, "error": 0.0}
lock = threading.Lock()


def tick():
    while True:
        time.sleep(1)
        with lock:
            counters["ok"] += 10
            if state["errors"]:
                counters["error"] += 2


def metrics():
    with lock:
        ok, error, anon = counters["ok"], counters["error"], state["anonymization"]
    lines = [
        "# TYPE http_server_requests_seconds histogram",
        f'http_server_requests_seconds_bucket{{application="gymprint",method="GET",status="200",uri="/api/plans",le="0.1"}} {ok}',
        f'http_server_requests_seconds_bucket{{application="gymprint",method="GET",status="200",uri="/api/plans",le="+Inf"}} {ok}',
        f'http_server_requests_seconds_count{{application="gymprint",method="GET",status="200",uri="/api/plans"}} {ok}',
        f'http_server_requests_seconds_sum{{application="gymprint",method="GET",status="200",uri="/api/plans"}} {ok * 0.02}',
        f'http_server_requests_seconds_bucket{{application="gymprint",method="GET",status="500",uri="/api/plans",le="0.1"}} {error}',
        f'http_server_requests_seconds_bucket{{application="gymprint",method="GET",status="500",uri="/api/plans",le="+Inf"}} {error}',
        f'http_server_requests_seconds_count{{application="gymprint",method="GET",status="500",uri="/api/plans"}} {error}',
        f'http_server_requests_seconds_sum{{application="gymprint",method="GET",status="500",uri="/api/plans"}} {error * 0.02}',
        "# TYPE gymprint_program_automation_last_tick_seconds gauge",
        f'gymprint_program_automation_last_tick_seconds{{application="gymprint"}} {time.time()}',
    ]
    if anon:
        lines += ["# TYPE gymprint_ai_anonymization_failures_total counter",
                  f'gymprint_ai_anonymization_failures_total{{application="gymprint",check="canary_leak"}} {anon}']
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_text(self, status, body, kind="text/plain"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/management/health"):
            up = state["health"] == "UP"
            self.send_text(200 if up else 503, f'{{"status":"{state["health"]}"}}', "application/json")
        elif path == "/management/prometheus":
            if self.headers.get("Authorization") != f"Bearer {TOKEN}":
                self.send_text(401, "")
            else:
                self.send_text(200, metrics(), "text/plain; version=0.0.4")
        else:
            self.send_text(404, "")

    def do_POST(self):
        mode = self.path.rsplit("/", 1)[-1]
        with lock:
            if mode == "down":
                state["health"] = "DOWN"
            elif mode == "up":
                state["health"] = "UP"
            elif mode == "errors":
                state["errors"] = True
            elif mode == "anonymization":
                state["anonymization"] += 1
            elif mode == "ok":
                state["errors"] = False
        self.send_text(200, mode)


# Eine Logzeile wie die Anwendung (ECS-JSON), damit die Probe die Pipeline von Alloy nach Loki prüfen kann
print('{"@timestamp":"%s","log.level":"WARN","log.logger":"app.gymprint.Stub","message":"Stub bereit https://example.org/x?code=123456","correlationId":"probe-0000-1111"}'
      % time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), flush=True)
threading.Thread(target=tick, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
