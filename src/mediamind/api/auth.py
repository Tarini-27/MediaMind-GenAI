"""Login, sign-up, sessions and search history (Role 4).

Who the caller is comes from the session cookie, never from a `user_id` the browser sends: before this, any
client could ask for `user_id=demo` and get demo's library. `who()` is called by every endpoint.

- Passwords: scrypt (memory-hard, standard library), random salt per user, constant-time comparison.
- Sessions: a random 256-bit token in an HttpOnly, SameSite=Lax cookie. Only its SHA-256 is stored.
- Brute force: after N failed logins the username is locked for a few minutes (in memory; per process).
- Unknown user and wrong password give the same message, and both run scrypt, so usernames can't be probed.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, Response

from mediamind.config import get_config
from mediamind.control.guardrails import mask_pii
from mediamind.db import connect, now

COOKIE = "mm_session"
USERNAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,31}$")
_N, _R, _P = 2 ** 14, 8, 1
_failed: dict[str, list[float]] = {}        # username -> times of recent failures


def auth_required() -> bool:
    """`auth.required` in the config decides; MEDIAMIND_AUTH=on/off overrides it (tests use both)."""
    env = os.environ.get("MEDIAMIND_AUTH", "").lower()
    return env == "on" if env in ("on", "off") else get_config().auth.required


# ------------------------------------------------------------------ passwords
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored:
        hashlib.scrypt(password.encode(), salt=b"0" * 16, n=_N, r=_R, p=_P, dklen=32)   # same cost either way
        return False
    _, salt, want = stored.split("$")
    got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=_N, r=_R, p=_P, dklen=32)
    return hmac.compare_digest(got.hex(), want)


def validate(username: str, password: str) -> str:
    u = (username or "").strip().lower()
    if not USERNAME.match(u):
        raise HTTPException(400, "username: 3 to 32 characters, letters, digits, . _ -")
    if not 8 <= len(password or "") <= 128:
        raise HTTPException(400, "password: 8 to 128 characters")
    return u


def create_user(username: str, password: str) -> str:
    u = validate(username, password)
    with connect() as c:
        if c.execute("SELECT 1 FROM users WHERE id = ?", (u,)).fetchone():
            raise HTTPException(409, "that username is taken")
        c.execute("INSERT INTO users (id, created_at, password_hash) VALUES (?, ?, ?)", (u, now(), hash_password(password)))
    return u


def set_password(user_id: str, password: str) -> None:
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO users (id, created_at) VALUES (?, ?)", (user_id, now()))
        c.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id))


def authenticate(username: str, password: str) -> str:
    cfg = get_config().auth
    u = (username or "").strip().lower()
    recent = [t for t in _failed.get(u, []) if t > time.time() - cfg.lockout_minutes * 60]
    _failed[u] = recent
    if len(recent) >= cfg.max_failed_logins:
        raise HTTPException(429, f"too many attempts; try again in {cfg.lockout_minutes} minutes")
    with connect() as c:
        r = c.execute("SELECT password_hash FROM users WHERE id = ?", (u,)).fetchone()
    if not check_password(password or "", r["password_hash"] if r else None):
        _failed[u].append(time.time())
        raise HTTPException(401, "wrong username or password")
    _failed.pop(u, None)
    return u


# ------------------------------------------------------------------- sessions
def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(response: Response, user_id: str) -> None:
    cfg = get_config().auth
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(hours=cfg.session_hours)
    with connect() as c:
        c.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                  (_digest(token), user_id, now(), expires.isoformat(timespec="seconds")))
    response.set_cookie(COOKIE, token, max_age=cfg.session_hours * 3600, httponly=True, samesite="lax",
                        secure=cfg.cookie_secure, path="/")


def end_session(request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        with connect() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))
    response.delete_cookie(COOKIE, path="/")


def session_user(request: Request) -> str | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with connect() as c:
        r = c.execute("SELECT user_id, expires_at FROM sessions WHERE token_hash = ?", (_digest(token),)).fetchone()
        if r and r["expires_at"] < now():
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))
            return None
    return r["user_id"] if r else None


def who(request: Request, claimed: str | None = None) -> str:
    """The caller's user id. With login on, only the session decides and any claimed id is ignored."""
    if not auth_required():
        # Login off (team development): trust the request, or fall back to the single demo user.
        return claimed or get_config().auth.default_user
    user = session_user(request)
    if not user:
        raise HTTPException(401, "log in first")
    return user


# -------------------------------------------------------------- search history
def record_search(user_id: str, query: str, run_id: str | None = None, conversation_id: str | None = None,
                  follow_up: bool = False) -> None:
    """Remember a search (PII masked) and the run that answered it, so the chat can be reopened from its trace.
    A follow-up is stored as another turn of the same conversation."""
    q = " ".join(mask_pii(query).split())[:200]
    if not q:
        return
    keep = get_config().auth.history_size
    with connect() as c:
        if not follow_up:        # asking the same question again moves it to the top instead of duplicating it
            c.execute("DELETE FROM searches WHERE user_id = ? AND lower(query) = lower(?) AND "
                      "(conversation_id IS NULL OR conversation_id NOT IN (SELECT conversation_id FROM searches "
                      " WHERE user_id = ? AND conversation_id IS NOT NULL GROUP BY conversation_id HAVING count(*) > 1))",
                      (user_id, q, user_id))
        c.execute("INSERT INTO searches (user_id, query, created_at, run_id, conversation_id) VALUES (?, ?, ?, ?, ?)",
                  (user_id, q, now(), run_id, conversation_id))
        c.execute("DELETE FROM searches WHERE user_id = ? AND id NOT IN "
                  "(SELECT id FROM searches WHERE user_id = ? ORDER BY id DESC LIMIT ?)", (user_id, user_id, keep))


def history(user_id: str, prefix: str = "", limit: int = 8) -> list[str]:
    with connect() as c:
        rows = c.execute("SELECT query FROM searches WHERE user_id = ? AND lower(query) LIKE ? ESCAPE '\\' "
                         "ORDER BY id DESC LIMIT ?",
                         (user_id, "%" + re.sub(r"([%_\\])", r"\\\1", prefix.lower().strip()) + "%", limit)).fetchall()
    return [r["query"] for r in rows]


def chats(user_id: str, limit: int = 30) -> list[dict]:
    """Past chats for the side menu, newest first: one entry per conversation, titled by its first question."""
    with connect() as c:
        rows = c.execute("SELECT id, query, run_id, created_at, conversation_id FROM searches WHERE user_id = ? "
                         "ORDER BY id DESC", (user_id,)).fetchall()
    out: dict[str, dict] = {}
    for r in rows:                                   # newest first, so the first row seen is the latest turn
        key = r["conversation_id"] or f"row{r['id']}"
        if key not in out:
            out[key] = {**dict(r), "turns": 0}
        e = out[key]
        e["turns"] += 1
        e["id"], e["query"] = r["id"], r["query"]    # ends as the conversation's first turn: its id and question
    return list(out.values())[:limit]


def _turns(c, user_id: str, chat_id: int) -> list[dict]:
    r = c.execute("SELECT id, conversation_id FROM searches WHERE id = ? AND user_id = ?", (chat_id, user_id)).fetchone()
    if r is None:
        return []
    if not r["conversation_id"]:
        rows = c.execute("SELECT id, query, run_id, created_at, conversation_id FROM searches WHERE id = ?", (chat_id,))
    else:
        rows = c.execute("SELECT id, query, run_id, created_at, conversation_id FROM searches WHERE user_id = ? AND "
                         "conversation_id = ? ORDER BY id", (user_id, r["conversation_id"]))
    return [dict(x) for x in rows.fetchall()]


def chat(user_id: str, chat_id: int) -> dict | None:
    """A chat and its turns (oldest first); chat_id can be any turn's id."""
    with connect() as c:
        turns = _turns(c, user_id, chat_id)
    return {**turns[0], "turns": turns} if turns else None


def delete_chat(user_id: str, chat_id: int) -> bool:
    """Delete a chat with all its turns."""
    with connect() as c:
        ids = [t["id"] for t in _turns(c, user_id, chat_id)]
        return bool(ids) and c.execute(f"DELETE FROM searches WHERE user_id = ? AND id IN ({','.join('?' * len(ids))})",
                                       (user_id, *ids)).rowcount > 0


def clear_history(user_id: str) -> int:
    with connect() as c:
        return c.execute("DELETE FROM searches WHERE user_id = ?", (user_id,)).rowcount
