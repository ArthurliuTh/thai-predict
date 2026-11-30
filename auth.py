"""Login with usernames and PBKDF2-hashed passwords kept in Streamlit secrets.

Fails closed: with no users configured, only the setup page is shown. Passwords are never stored,
only salted hashes; five wrong tries lock that username for five minutes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import threading
import time

ALGO = "pbkdf2_sha256"
ITERATIONS = 600_000      # OWASP's current advice for PBKDF2-HMAC-SHA256
MAX_FAILS = 5
LOCK_SECONDS = 300
ROLES = ("admin", "viewer")
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")


def hash_password(password: str, *, iterations: int = ITERATIONS, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return f"{ALGO}${iterations}${b64(salt)}${b64(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt, want = stored.split("$")
        if algo != ALGO:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.b64decode(salt), int(iters))
        return hmac.compare_digest(dk, base64.b64decode(want))
    except (ValueError, TypeError):
        return False


_DUMMY = hash_password("not-a-real-password", salt=b"0" * 16)


def load_users(secrets) -> dict[str, dict]:
    """{username: {name, role, password_hash}} from the [users.<name>] tables in secrets."""
    users = {}
    for raw, info in dict(secrets.get("users") or {}).items():
        info = dict(info or {})
        name = str(raw).strip().lower()
        if not USERNAME_RE.match(name) or not str(info.get("password_hash", "")).startswith(ALGO + "$"):
            continue
        role = str(info.get("role", "viewer")).strip().lower()
        users[name] = {"name": str(info.get("name") or name), "role": role if role in ROLES else "viewer",
                       "password_hash": str(info["password_hash"]).strip()}
    return users


class Guard:
    """Counts wrong passwords per username across every session of the app."""

    def __init__(self):
        self._lock, self._fails = threading.Lock(), {}

    def locked_for(self, username: str) -> int:
        with self._lock:
            n, until = self._fails.get(username, (0, 0.0))
            return max(0, int(until - time.time()))

    def failed(self, username: str) -> None:
        with self._lock:
            if len(self._fails) > 5000:      # keep memory bounded if someone sprays random usernames
                now = time.time()
                self._fails = {k: v for k, v in self._fails.items() if v[1] > now}
            n, until = self._fails.get(username, (0, 0.0))
            n += 1
            self._fails[username] = (0, time.time() + LOCK_SECONDS) if n >= MAX_FAILS else (n, until)

    def passed(self, username: str) -> None:
        with self._lock:
            self._fails.pop(username, None)


def check_login(users: dict, guard: Guard, username: str, password: str) -> tuple[dict | None, str]:
    """Returns (user, "") on success, or (None, message in Thai)."""
    name = (username or "").strip().lower()
    wait = guard.locked_for(name)
    if wait:
        return None, f"ใส่รหัสผิดหลายครั้ง ลองใหม่ได้ในอีก {max(1, round(wait / 60))} นาที"
    user = users.get(name)
    ok = verify_password(password or "", user["password_hash"] if user else _DUMMY) and user is not None
    if not ok:
        guard.failed(name)
        return None, "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง"
    guard.passed(name)
    return {"username": name, "name": user["name"], "role": user["role"]}, ""


def secrets_snippet(username: str, name: str, role: str, password: str) -> str:
    return (f'[users.{username}]\nname = "{name}"\nrole = "{role}"\n'
            f'password_hash = "{hash_password(password)}"\n')
