#!/usr/bin/env python3
"""Zero-dependency HTTP server for the Claude Code dashboard.

Serves index.html and exposes GET /api/state from the shared state file.
"""
import http.server
import json
import os
import socket
import sys
import signal
from pathlib import Path

STATE_FILE = "/tmp/claude-dashboard-state.json"
DASHBOARD_DIR = Path(__file__).resolve().parent
PORT = 3000

EMPTY_STATE = {
    "activity": {"state": "idle", "tool_name": "", "detail": "", "phase": "", "updated_at": 0},
    "log": [],
    "session": {},
}


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/state":
            self._serve_state()
        elif self.path in ("/", "/index.html"):
            self._serve_file(DASHBOARD_DIR / "index.html", "text/html")
        else:
            self.send_error(404)

    def _serve_state(self):
        try:
            with open(STATE_FILE, "r") as f:
                data = f.read()
            # Validate it's valid JSON
            json.loads(data)
        except (FileNotFoundError, json.JSONDecodeError, IOError):
            data = json.dumps(EMPTY_STATE)

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data.encode())

    def _serve_file(self, filepath, content_type):
        try:
            content = filepath.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_error(404)

    def log_message(self, format, *args):
        pass  # Silent — runs in background


def main():
    port = PORT
    for i, arg in enumerate(sys.argv[1:], 1):
        if arg == "--port" and i < len(sys.argv) - 1:
            port = int(sys.argv[i + 1])

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), DashboardHandler)
    server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    def shutdown(sig, frame):
        server.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    print(f"Dashboard server running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
