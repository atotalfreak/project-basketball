"""Project Basketball — accounts API on Vercel (Neon Lakebase Postgres).

A single WSGI function handling every /api/* route (vercel.json rewrites
/api/* here). Mirrors scripts/serve_app.py's SQLite API contract exactly,
so the frontend works unchanged against either backend:

    GET    /api/ping     — presence probe (frontend falls back to localStorage)
    POST   /api/signup   {email, name, password} → {token, user}
    POST   /api/login    {email, password}        → {token, user}
    POST   /api/logout   (Bearer)                 → {ok}
    GET    /api/me       (Bearer)                 → {user, draft}
    GET    /api/draft    (Bearer)                 → {draft}
    PUT    /api/draft    (Bearer) {draft}         → {ok}

Passwords are stored salted + hashed (PBKDF2-SHA256, 120k iterations).
"""
import hashlib
import json
import os
import re
import secrets
import time

import psycopg
from flask import Flask, jsonify, request

app = Flask(__name__)

DATABASE_URL = os.environ.get("DATABASE_URL", "")
SESSION_TTL = 30 * 24 * 3600          # 30 days
PBKDF2_ITERS = 120_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    pass_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS drafts (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    data JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def db():
    return psycopg.connect(DATABASE_URL, autocommit=True)


def init_schema():
    if not DATABASE_URL:
        return
    try:
        with db() as conn:
            conn.execute(SCHEMA)
    except Exception:
        pass   # cold-start race — next request retries


init_schema()


class ApiError(Exception):
    def __init__(self, status, msg):
        self.status, self.msg = status, msg


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return resp


def hash_pass(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ITERS).hex()


def auth_user(token):
    """Return {id, email, name} for a session token, or None."""
    if not token:
        return None
    with db() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < %s", (time.time(),))
        row = conn.execute(
            "SELECT u.id, u.email, u.name FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token = %s AND s.expires_at > %s",
            (token, time.time()),
        ).fetchone()
    return {"id": row[0], "email": row[1], "name": row[2]} if row else None


def bearer():
    h = request.headers.get("Authorization", "")
    return h[7:] if h.startswith("Bearer ") else None


_fail_log = {}   # ip → failure timestamps (per serverless instance)

def too_many_fails(ip):
    now = time.time()
    stamps = [t for t in _fail_log.get(ip, []) if now - t < 600]
    _fail_log[ip] = stamps
    return len(stamps) >= 8


def note_fail(ip):
    _fail_log.setdefault(ip, []).append(time.time())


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
    with db() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone():
            raise ApiError(409, "An account with this email already exists — try logging in.")
        salt = secrets.token_hex(16)
        conn.execute(
            "INSERT INTO users (email, name, pass_hash, salt) VALUES (%s,%s,%s,%s)",
            (email, name, hash_pass(password, salt), salt),
        )
    return api_login(body, ip)


def api_login(body, ip):
    if too_many_fails(ip):
        raise ApiError(429, "Too many attempts — wait a few minutes and try again.")
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    with db() as conn:
        row = conn.execute(
            "SELECT id, email, name, pass_hash, salt FROM users WHERE email = %s", (email,)
        ).fetchone()
    if not row:
        note_fail(ip)
        raise ApiError(401, "No account with that email — create one first.")
    if hash_pass(password, row[4]) != row[3]:
        note_fail(ip)
        raise ApiError(401, "Wrong password for that account.")
    token = secrets.token_hex(32)
    with db() as conn:
        conn.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (%s,%s,%s)",
                     (token, row[0], time.time() + SESSION_TTL))
    return {"token": token, "user": {"email": row[1], "name": row[2]}}


def api_me(token):
    user = auth_user(token)
    if not user:
        raise ApiError(401, "Session expired — log in again.")
    with db() as conn:
        row = conn.execute("SELECT data FROM drafts WHERE user_id = %s", (user["id"],)).fetchone()
    return {"user": {"email": user["email"], "name": user["name"]},
            "draft": row[0] if row else None}


def api_get_draft(token):
    user = auth_user(token)
    if not user:
        raise ApiError(401, "Session expired — log in again.")
    with db() as conn:
        row = conn.execute("SELECT data FROM drafts WHERE user_id = %s", (user["id"],)).fetchone()
    return {"draft": row[0] if row else None}


def api_put_draft(token, body):
    user = auth_user(token)
    if not user:
        raise ApiError(401, "Session expired — log in again.")
    draft = body.get("draft")
    if not isinstance(draft, dict):
        raise ApiError(400, "Draft payload must be an object.")
    if len(json.dumps(draft)) > 512_000:
        raise ApiError(413, "Draft state too large.")
    with db() as conn:
        conn.execute(
            """INSERT INTO drafts (user_id, data, updated_at) VALUES (%s,%s,now())
               ON CONFLICT (user_id) DO UPDATE SET data = EXCLUDED.data, updated_at = now()""",
            (user["id"], json.dumps(draft)),
        )
    return {"ok": True}


def api_logout(token):
    if token:
        with db() as conn:
            conn.execute("DELETE FROM sessions WHERE token = %s", (token,))
    return {"ok": True}


# ---------------- routes ----------------

@app.get("/api/ping")
def ping():
    return jsonify({"ok": True, "service": "project-basketball"})


@app.post("/api/signup")
def signup():
    try:
        return jsonify(api_signup(request.get_json(force=True, silent=True) or {}, request.remote_addr or ""))
    except ApiError as e:
        return jsonify({"error": e.msg}), e.status


@app.post("/api/login")
def login():
    try:
        return jsonify(api_login(request.get_json(force=True, silent=True) or {}, request.remote_addr or ""))
    except ApiError as e:
        return jsonify({"error": e.msg}), e.status


@app.post("/api/logout")
def logout():
    return jsonify(api_logout(bearer()))


@app.get("/api/me")
def me():
    try:
        return jsonify(api_me(bearer()))
    except ApiError as e:
        return jsonify({"error": e.msg}), e.status


@app.get("/api/draft")
def get_draft():
    try:
        return jsonify(api_get_draft(bearer()))
    except ApiError as e:
        return jsonify({"error": e.msg}), e.status


@app.put("/api/draft")
def put_draft():
    try:
        return jsonify(api_put_draft(bearer(), request.get_json(force=True, silent=True) or {}))
    except ApiError as e:
        return jsonify({"error": e.msg}), e.status
