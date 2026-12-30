"""Small local web service: the website with live data and a working assistant, plus the endpoints n8n calls.

  python -m ecr.service        then open http://127.0.0.1:8765

It listens on this computer only. The endpoints that change something need the header
X-Token with the value of ECR_TOKEN from .env.
"""
import hmac
import json
import os
import runpy
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import alerts, assistant, config, daily, export

PORT = int(os.getenv("ECR_PORT", "8765"))
TOKEN = os.getenv("ECR_TOKEN", "")
running = threading.Lock()
SITE = runpy.run_path(str(config.ROOT / "site" / "build.py"))  # the same page the public site shows
FILES = {
    "/style.css": (config.ROOT / "site" / "style.css", "text/css"),
    "/app.js": (config.ROOT / "site" / "app.js", "text/javascript"),
    "/icons.svg": (config.ROOT / "site" / "icons.svg", "image/svg+xml"),
    "/dashboard.png": (config.ROOT / "docs" / "dashboard.png", "image/png"),
}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            if self.path == "/":
                self.reply(200, SITE["page"]().encode(), "text/html")
            elif self.path == "/data.json":
                self.reply(200, SITE["bundle"](export.data(), live=True))
            elif self.path in FILES:
                path, kind = FILES[self.path]
                self.reply(200, path.read_bytes(), kind)
            else:
                self.reply(404, {"error": "not found"})
        except Exception as exc:
            self.log_error("%r", exc)
            self.reply(500, {"error": "the page could not be built; see the log"})

    def do_POST(self):
        # Requiring JSON keeps other websites open in the browser from calling these endpoints.
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "send application/json"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > 100_000:
            return self.reply(413, {"error": "too large"})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/ask":
                question = str(body.get("question", "")).strip()[:500]
                return self.reply(200, assistant.ask(question)) if question else self.reply(400, {"error": "no question"})
            if self.path not in ("/run/daily", "/alerts/sent"):
                return self.reply(404, {"error": "not found"})
            if not TOKEN or not hmac.compare_digest(self.headers.get("X-Token", ""), TOKEN):
                return self.reply(401, {"error": "wrong or missing token"})
            if self.path == "/alerts/sent":
                alerts.mark_sent(body["date"], body["kinds"])
                return self.reply(200, {"ok": True})
            # n8n sends catch_up when it starts. The run then happens only if today's was missed.
            catch_up = body.get("catch_up") is True
            if catch_up and not daily.missed():
                return self.reply(200, {"ok": True, "skipped": True, "alert": False, "text": "Nothing to catch up on."})
            if not running.acquire(blocking=False):
                if catch_up:
                    return self.reply(200, {"ok": True, "skipped": True, "alert": False, "text": "A run is in progress."})
                return self.reply(409, {"error": "a run is already in progress"})
            try:
                # Problems are reported in the body. An HTTP error here would mean the run itself crashed.
                self.reply(200, daily.run())
            finally:
                running.release()
        except Exception as exc:
            self.log_error("%r", exc)
            self.reply(500, {"error": str(exc)[:500]})


if __name__ == "__main__":
    if sys.stderr is None:  # started by pythonw, which has no console: write to a file instead
        (config.ROOT / "logs").mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(config.ROOT / "logs" / "service.log", "a", encoding="utf-8", buffering=1)
    print(f"http://127.0.0.1:{PORT}" + ("" if TOKEN else "  (ECR_TOKEN is not set, so /run/daily is off)"))
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
