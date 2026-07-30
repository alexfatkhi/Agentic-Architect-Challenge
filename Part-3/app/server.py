#!/usr/bin/env python3
"""HTTP server: serve the web UI, parse documents, run the agent, + logging (AgentOps).

The agent/tool/document logic lives in agent.py; this file focuses on the HTTP
layer, input validation, error handling, and observability.
Run:  python server.py  ->  http://localhost:8600
"""

import base64
import json
import logging
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler

from openai import OpenAI

import agent

# Whitelist of static files (safe from path traversal). Value = (file path, MIME type).
STATIC = {
    "/": (agent.WEB_DIR / "index.html", "text/html; charset=utf-8"),
    "/index.html": (agent.WEB_DIR / "index.html", "text/html; charset=utf-8"),
    "/style.css": (agent.WEB_DIR / "style.css", "text/css; charset=utf-8"),
    "/script.js": (agent.WEB_DIR / "script.js", "application/javascript; charset=utf-8"),
    "/sample_document.md": (agent.DATA_DIR / "sample_document.md", "text/plain; charset=utf-8"),
}


def _setup_log():
    """Logger to console + rotating file logs/agent.log."""
    log = logging.getLogger("docchat")
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%H:%M:%S")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    log.addHandler(console)
    try:
        agent.LOG_DIR.mkdir(exist_ok=True)
        file_handler = RotatingFileHandler(agent.LOG_DIR / "agent.log", maxBytes=1_000_000,
                                           backupCount=3, encoding="utf-8")
        file_handler.setFormatter(fmt)
        log.addHandler(file_handler)
    except OSError:
        log.warning("could not create log folder; console only")
    return log


log = _setup_log()
# One client reused (thread-safe for requests).
_client = OpenAI(api_key=agent.API_KEY, base_url=agent.BASE_URL) if agent.API_KEY else None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence built-in logging; we have our own logger
        pass

    def _send(self, code, content_type, data: bytes):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._json(200, {"status": "ok", "model": agent.MODEL,
                             "key_configured": bool(agent.API_KEY)})
            return
        entry = STATIC.get(path)
        if not entry:
            self._send(404, "text/plain; charset=utf-8", b"Not found")
            return
        file, content_type = entry
        if not file.exists():
            self._send(404, "text/plain; charset=utf-8", b"File missing")
            return
        self._send(200, content_type, file.read_bytes())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > agent.MAX_BODY_BYTES:
            self._json(413, {"error": "Request too large."})
            return
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "Body is not valid JSON."})
            return
        if self.path == "/api/upload":
            self._handle_upload(payload)
        elif self.path == "/api/chat":
            self._handle_chat(payload)
        else:
            self._json(404, {"error": "not found"})

    def _handle_upload(self, payload):
        req_id = uuid.uuid4().hex[:8]
        try:
            name = payload.get("filename", "")
            data = base64.b64decode(payload.get("data_base64", ""))
            if len(data) > agent.MAX_UPLOAD_BYTES:
                raise agent.DocumentError("File too large (max 8 MB).")
            text = agent.extract_text(name, data)
            if not text:
                raise agent.DocumentError("Empty document / no readable text.")
            log.info("[%s] upload ok name=%s bytes=%d chars=%d", req_id, name, len(data), len(text))
            self._json(200, {"text": text, "chars": len(text), "name": name})
        except agent.DocumentError as e:
            log.info("[%s] upload rejected: %s", req_id, e)
            self._json(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            log.exception("[%s] upload failed", req_id)
            self._json(500, {"error": f"Failed to read file: {e}"})

    def _handle_chat(self, payload):
        req_id = uuid.uuid4().hex[:8]
        t0 = time.monotonic()
        history = payload.get("history", []) or []
        document = payload.get("document", "") or ""
        if len(history) > agent.MAX_HISTORY_MESSAGES:  # prevent the context from ballooning
            history = history[-agent.MAX_HISTORY_MESSAGES:]

        # No document yet -> answer instantly without calling the LLM.
        if not agent.has_document(document):
            log.info("[%s] chat status=no_document", req_id)
            self._json(200, {"reply": (
                "There is no document yet. Upload a file (PDF, TXT, or DOCX) first "
                "using the button in the left panel, then I can answer your questions."
            ), "notes": []})
            return

        if _client is None:
            self._json(500, {"error": "Kimi API key is not set in .env"})
            return

        try:
            reply, notes, meta = agent.run_turn(_client, history, document, logger=log)
            log.info("[%s] chat status=ok latency=%dms tool_calls=%d iterations=%d tokens=%d",
                     req_id, int((time.monotonic() - t0) * 1000),
                     meta["tool_calls"], meta["iterations"], meta["total_tokens"])
            self._json(200, {"reply": reply, "notes": notes})
        except Exception as e:  # noqa: BLE001
            message = str(e)
            if "429" in message or "overload" in message.lower():
                message = "The AI server (Kimi) is busy. Wait a moment, then send again."
            log.warning("[%s] chat error: %s", req_id, e)
            self._json(500, {"error": message})


def main():
    if not agent.API_KEY:
        log.warning("No API key in .env yet (chat will error until it is set).")
    log.info("DocChat running at http://localhost:%d (model: %s)", agent.PORT, agent.MODEL)
    log.info("Press Ctrl+C to stop.")
    server = ThreadingHTTPServer(("127.0.0.1", agent.PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Stopped.")
        server.shutdown()


if __name__ == "__main__":
    main()
