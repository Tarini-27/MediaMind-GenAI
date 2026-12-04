"""Signed approvals (lecture p.38: bind the approval to the exact call and sign it with a key the agent cannot reach).

When a person clicks Approve, the server signs (proposal id, user, action, payload hash, approval time) with
HMAC-SHA256. Every write checks that signature first. The payload hash alone proves WHAT was approved, but anyone
can compute it: something that can write to the database could mark a proposal approved with a correct hash.
A valid signature can only come from the key, and the key is only used by the human Approve endpoint.

Where the key lives (never in the database, never in a trace, never sent to a model):
  APPROVAL_SIGNING_KEY  env var (e.g. in .env), if set
  otherwise a random 32-byte key in APPROVAL_KEY_FILE, default `approval.key` next to the database
  (Docker: the mediamind-state volume), created on first use with owner-only permissions.
The agents have no tool that reads files or the environment, so they cannot reach it.
Rotating the key (delete the file or change the env var) voids approvals that are signed but not yet executed.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
from pathlib import Path

_lock = threading.Lock()
_cache: tuple[str, bytes] | None = None      # (source, key)


def _key_file() -> Path:
    if p := os.environ.get("APPROVAL_KEY_FILE"):
        return Path(p)
    from mediamind.db import db_path
    return db_path().parent / "approval.key"


def _key() -> bytes:
    global _cache
    env = os.environ.get("APPROVAL_SIGNING_KEY", "")
    source = "env" if env else str(_key_file())
    with _lock:
        if _cache and _cache[0] == source:
            return _cache[1]
        if env:
            key = env.encode("utf-8")
        else:
            path = _key_file()
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as f:
                    f.write(secrets.token_hex(32))
            key = path.read_text().strip().encode("utf-8")
        if len(key) < 16:
            raise RuntimeError("approval signing key is too short (need at least 16 characters)")
        _cache = (source, key)
        return key


def key_id() -> str:
    """Short public fingerprint of the key in use (shown with each approval; the key itself never leaves)."""
    return hashlib.sha256(_key()).hexdigest()[:8]


def _message(proposal_id: str, user_id: str, action: str, approved_hash: str, approved_at: str) -> bytes:
    return "\n".join(["mediamind-approval-v1", proposal_id, user_id, action, approved_hash, approved_at]).encode("utf-8")


def sign(proposal_id: str, user_id: str, action: str, approved_hash: str, approved_at: str) -> str:
    mac = hmac.new(_key(), _message(proposal_id, user_id, action, approved_hash, approved_at), hashlib.sha256)
    return f"{key_id()}:{mac.hexdigest()}"


def verify(signature: str | None, proposal_id: str, user_id: str, action: str, approved_hash: str | None,
           approved_at: str | None) -> bool:
    if not signature or not approved_hash or not approved_at or ":" not in signature:
        return False
    expected = sign(proposal_id, user_id, action, approved_hash, approved_at)
    return hmac.compare_digest(signature, expected)


def reset_cache() -> None:
    """Tests: pick up a changed key."""
    global _cache
    with _lock:
        _cache = None
