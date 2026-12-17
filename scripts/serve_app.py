#!/usr/bin/env python3
"""Project Basketball — app server: static files + SSE data push + accounts API.

Serves the app exactly like a static file server, plus:
  GET  /events      — Server-Sent Events stream; a `data` event fires the moment
                      app/data/data.json changes (pipeline republished it).
  GET  /stats       — tiny status JSON (SSE subscriber count).
  Accounts API (SQLite, stdlib only) — lets visitors create real accounts and
  keep their draft/roster state in the server database:
      GET    /api/ping     — presence probe (frontend falls back to localStorage)
      POST   /api/signup   {email, name, password} → {token, user}
      POST   /api/login    {email, password}        → {token, user}
      POST   /api/logout   (Bearer)                 → {ok}
      GET    /api/me       (Bearer)                 → {user, draft}
      GET    /api/draft    (Bearer)                 → {draft}
      PUT    /api/draft    (Bearer) {draft}         → {ok}

Zero third-party dependencies. Run:
      python3 scripts/serve_app.py [port]     # default 8000
"""
import functools
import hashlib
import http.server
import json
import os
import re
import secrets
import socketserver
import sqlite3
import threading
import time

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
# fingerprint.json is the LAST file the pipeline writes — watching it guarantees
# every push fires only when the whole dataset (data.json + data.js + marker)
# is already on disk, never mid-publish.
SIGNAL_FILE = os.path.join(ROOT, "data", "fingerprint.json")
DB_PATH = os.path.join(ROOT, "data", "pb.sqlite")
PORT = int(__import__("sys").argv[1]) if len(__import__("sys").argv) > 1 else 8000

SESSION_TTL = 30 * 24 * 3600          # 30 days
PBKDF2_ITERS = 120_000

_lock = threading.Lock()              # guards _subscribers and the DB handle
_subscribers = set()                  # open SSE response writer objects

# ---------------- database ----------------

_db = None
_db_lock = threading.RLock()

def db():
    global _db
    if _db is None:
        _db = sqlite3.connect(DB_PATH, check_same_thread=False)
        _db.row_factory = sqlite3.Row
        _db.execute("PRAGMA journal_mode=WAL")
        _db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            pass_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS drafts (
            user_id INTEGER PRIMARY KEY,
            data TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)
        _db.commit()
    return _db

def hash_pass(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ITERS).hex()

def purge_expired_sessions():
    with _db_lock:
        db().execute("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
        db().commit()

def auth_user(token):
    """Return the user row for a session token, or None."""
    if not token:
        return None
    with _db_lock:
        purge_expired_sessions()
        row = db().execute(
            "SELECT u.id, u.email, u.name FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token = ? AND s.expires_at > ?",
            (token, time.time()),
        ).fetchone()
    return dict(row) if row else None

# simple failed-login throttle: max 8 failures per IP per 10 minutes
_fail_log = {}

def too_many_fails(ip):
    now = time.time()
    stamps = [t for t in _fail_log.get(ip, []) if now - t < 600]
    _fail_log[ip] = stamps
    return len(stamps) >= 8

def note_fail(ip):
    _fail_log.setdefault(ip, []).append(time.time())

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

class ApiError(Exception):
    def __init__(self, status, msg):
        self.status, self.msg = status, msg

def api_signup(body, ip):
    email = str(body.get("email", "")).strip().lower()
    name = str(body.get("name", "")).strip() or email.split("@")[0]
    password = str(body.get("password", ""))
    if not EMAIL_RE.match(email) or len(email) > 120:
        raise ApiError(400, "Enter a valid email address.")
    if len(name) > 40:
        raise ApiError(400, "Name is too long (40 characters max).")
    if len(password) < 4 or len(password) > 200:
        raise ApiError(400, "Password must be 4–200 characters.")
    with _db_lock:
        if db().execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise ApiError(409, "An account with this email already exists — try logging in.")
        salt = secrets.token_hex(16)
        db().execute(
            "INSERT INTO users (email, name, pass_hash, salt, created_at) VALUES (?,?,?,?,?)",
            (email, name, hash_pass(password, salt), salt,
             time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )
        db().commit()
    return api_login(body, ip)

def api_login(body, ip):
    if too_many_fails(ip):
        raise ApiError(429, "Too many attempts — wait a few minutes and try again.")
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    with _db_lock:
        row = db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row:
        note_fail(ip)
        raise ApiError(401, "No account with that email — create one first.")
    if hash_pass(password, row["salt"]) != row["pass_hash"]:
        note_fail(ip)
        raise ApiError(401, "Wrong password for that account.")
    token = secrets.token_hex(32)
    with _db_lock:
        db().execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?,?,?)",
                     (token, row["id"], time.time() + SESSION_TTL))
        db().commit()
    return {"token": token, "user": {"email": row["email"], "name": row["name"]}}

def api_me(token):
    user = auth_user(token)
    if not user:
        raise ApiError(401, "Session expired — log in again.")
    with _db_lock:
        row = db().execute("SELECT data FROM drafts WHERE user_id = ?", (user["id"],)).fetchone()
    return {"user": {"email": user["email"], "name": user["name"]},
            "draft": json.loads(row["data"]) if row else None}

def api_get_draft(token):
    user = auth_user(token)
    if not user:
        raise ApiError(401, "Session expired — log in again.")
    with _db_lock:
        row = db().execute("SELECT data FROM drafts WHERE user_id = ?", (user["id"],)).fetchone()
    return {"draft": json.loads(row["data"]) if row else None}

def api_put_draft(token, body):
    user = auth_user(token)
    if not user:
        raise ApiError(401, "Session expired — log in again.")
    draft = body.get("draft")
    if not isinstance(draft, dict):
        raise ApiError(400, "Draft payload must be an object.")
    if len(json.dumps(draft)) > 512_000:
        raise ApiError(413, "Draft state too large.")
    with _db_lock:
        db().execute(
            "INSERT INTO drafts (user_id, data, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
            (user["id"], json.dumps(draft), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())),
        )
        db().commit()
    return {"ok": True}

def api_logout(token):
    if token:
        with _db_lock:
            db().execute("DELETE FROM sessions WHERE token = ?", (token,))
            db().commit()
    return {"ok": True}

# ---------------- HTTP plumbing ----------------

def mtime_of_data():
    try:
        return os.path.getmtime(SIGNAL_FILE)
    except OSError:
        return 0

class AppRequestHandler(http.server.SimpleHTTPRequestHandler):
    # HTTP/1.1 + keep-alive is required for EventSource: on HTTP/1.0 responses
    # Chrome parses the first event and then stops reading the stream.
    protocol_version = "HTTP/1.1"

    # ---- helpers ----
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _bearer(self):
        h = self.headers.get("Authorization", "")
        return h[7:] if h.startswith("Bearer ") else None

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n > 1_000_000:
            raise ApiError(413, "Request too large.")
        raw = self.rfile.read(n) if n else b""
        return json.loads(raw or b"{}")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/ping":
            return self._json({"ok": True, "service": "project-basketball"})
        if path == "/api/me":
            try:
                return self._json(api_me(self._bearer()))
            except ApiError as e:
                return self._json({"error": e.msg}, e.status)
        if path == "/api/draft":
            try:
                return self._json(api_get_draft(self._bearer()))
            except ApiError as e:
                return self._json({"error": e.msg}, e.status)
        if path == "/events":
            return self._serve_events()
        if path == "/stats":
            with _lock:
                body = json.dumps({"sseSubscribers": len(_subscribers)}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()

    def do_POST(self):
        path = self.path.split("?")[0]
        ip = self.client_address[0]
        try:
            if path == "/api/signup":
                return self._json(api_signup(self._body(), ip))
            if path == "/api/login":
                return self._json(api_login(self._body(), ip))
            if path == "/api/logout":
                return self._json(api_logout(self._bearer()))
            if path == "/api/draft":
                try:
                    return self._json(api_put_draft(self._bearer(), self._body()))
                except ApiError as e:
                    return self._json({"error": e.msg}, e.status)
            return self._json({"error": "Unknown endpoint"}, 404)
        except ApiError as e:
            return self._json({"error": e.msg}, e.status)
        except (json.JSONDecodeError, ValueError):
            return self._json({"error": "Invalid JSON body"}, 400)
        except Exception:
            return self._json({"error": "Server error"}, 500)

    def do_PUT(self):
        return self.do_POST()

    # ---- SSE ----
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
    db()   # initialize the database at boot so failures surface immediately
    handler = functools.partial(AppRequestHandler, directory=ROOT)
    with AppServer(("", PORT), handler) as httpd:
        print(f"Project Basketball — http://localhost:{PORT}  (SSE push: /events · accounts API: /api/*, db: {DB_PATH})")
        httpd.serve_forever()

if __name__ == "__main__":
    main()
