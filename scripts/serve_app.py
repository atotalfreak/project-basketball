#!/usr/bin/env python3
"""Project Basketball — static app server with instant data push (SSE).

Serves the app exactly like a static file server, plus one extra endpoint:
  GET /events  — Server-Sent Events stream. A `data` event fires the moment
                 app/data/data.json changes (pipeline republished it), so every
                 open browser applies fresh data automatically — no reload by hand.

Zero dependencies (stdlib only). Run instead of `python -m http.server`:
    python3 scripts/serve_app.py [port]     # default 8000
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
# fingerprint.json is the LAST file the pipeline writes — watching it guarantees
# every push fires only when the whole dataset (data.json + data.js + marker)
# is already on disk, never mid-publish.
SIGNAL_FILE = os.path.join(ROOT, "data", "fingerprint.json")
PORT = int(__import__("sys").argv[1]) if len(__import__("sys").argv) > 1 else 8000

_lock = threading.Lock()
_subscribers = set()   # open SSE response writer objects


def mtime_of_data():
    try:
        return os.path.getmtime(SIGNAL_FILE)
    except OSError:
        return 0


class AppRequestHandler(http.server.SimpleHTTPRequestHandler):
    # HTTP/1.1 + keep-alive is required for EventSource: on HTTP/1.0 responses
    # Chrome parses the first event and then stops reading the stream.
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/events":
            self._serve_events()
            return
        if path == "/stats":
            with _lock:
                body = json.dumps({"sseSubscribers": len(_subscribers)}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    # default request logging to stderr (visible in process logs) — helpful
    # for verifying auto-reload behavior; silenced for /events heartbeats only.

    def _serve_events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        with _lock:
            _subscribers.add(self)
        try:
            # initial event so the client can sync immediately
            self.wfile.write(b"event: data\ndata: {}\n\n")
            self.wfile.flush()
            last_beat = time.time()
            while True:
                time.sleep(1)
                if time.time() - last_beat >= 25:   # heartbeat: detects closed sockets
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
                    last_beat = time.time()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with _lock:
                _subscribers.discard(self)

    def finish(self):
        try:
            super().finish()
        except (BrokenPipeError, ConnectionResetError):
            pass


def pusher():
    """Watch data.json; when it changes, notify every connected browser."""
    last = mtime_of_data()
    while True:
        time.sleep(1)
        mt = mtime_of_data()
        if mt != last:
            last = mt
            payload = json.dumps({"file": "fingerprint.json"}).encode()
            dead = []
            with _lock:
                clients = list(_subscribers)
            for w in clients:
                try:
                    w.wfile.write(b"event: data\ndata: " + payload + b"\n\n")
                    w.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    dead.append(w)
            for w in dead:
                with _lock:
                    _subscribers.discard(w)


class AppServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        import sys
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, BrokenPipeError, TimeoutError)):
            return  # client hung up mid-stream — normal, not an error
        super().handle_error(request, client_address)


def main():
    threading.Thread(target=pusher, daemon=True).start()
    handler = functools.partial(AppRequestHandler, directory=ROOT)
    with AppServer(("", PORT), handler) as httpd:
        print(f"Project Basketball — http://localhost:{PORT}  (SSE push: /events)")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
